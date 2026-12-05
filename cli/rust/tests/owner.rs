use std::{fs, os::unix::fs::PermissionsExt, process::Command};
#[test]
fn customer_transport_and_guards() {
    let dir = std::env::temp_dir().join(format!("fabricctl-test-{}", std::process::id()));
    fs::create_dir_all(&dir).unwrap();
    let fake = dir.join("kubectl");
    fs::write(&fake,r##"#!/usr/bin/env python3
import json,sys,os
args=sys.argv[1:]
with open(os.environ['CALLS'],'a') as f:f.write(json.dumps(args)+'\n')
if '--raw' in args: print(json.dumps({'ready':True,'apiVersion':'v1'}))
elif 'service' in args and 'kubernetes' in args:print(json.dumps({'metadata':{'uid':'cluster'}}))
else:
 x={'metadata':{'uid':'instance','resourceVersion':'12'},'spec':{'mode':os.environ.get('MODE','observe-only'),'applyEnabled':False,'componentAPI':{'validitySeconds':300}}}
 if 'patch' in args:x['spec']['componentAPI']['validitySeconds']=json.loads(args[args.index('-p')+1])['spec']['componentAPI']['validitySeconds']
 print(json.dumps(x))
"##).unwrap();
    fs::set_permissions(&fake, fs::Permissions::from_mode(0o700)).unwrap();
    let calls = dir.join("calls");
    let call = |args: &[&str], mode: &str| {
        Command::new(env!("CARGO_BIN_EXE_fabricctl"))
            .args([
                "--kubeconfig",
                "-owner-config",
                "--context",
                "-owner-context",
                "--namespace",
                "fabric",
            ])
            .args(args)
            .env(
                "PATH",
                format!("{}:{}", dir.display(), std::env::var("PATH").unwrap()),
            )
            .env("CALLS", &calls)
            .env("MODE", mode)
            .output()
            .unwrap()
    };
    let status = call(&["status"], "observe-only");
    assert!(
        status.status.success(),
        "{}",
        String::from_utf8_lossy(&status.stderr)
    );
    let logs = fs::read_to_string(&calls).unwrap();
    assert!(logs.contains("--kubeconfig=-owner-config"));
    assert!(logs.contains("--context=-owner-context"));
    let preview = call(&["validity", "owner", "--seconds", "120"], "observe-only");
    assert!(preview.status.success());
    assert!(fs::read_to_string(&calls)
        .unwrap()
        .contains("--dry-run=server"));
    let before = fs::read_to_string(&calls).unwrap();
    assert!(!call(
        &["validity", "--server=evil", "--seconds", "120"],
        "observe-only"
    )
    .status
    .success());
    assert_eq!(fs::read_to_string(&calls).unwrap(), before);
    assert!(!call(
        &["validity", "owner", "--seconds", "120", "--apply"],
        "observe-only"
    )
    .status
    .success());
    assert_eq!(fs::read_to_string(&calls).unwrap(), before);
    let old = fs::read_to_string(&calls)
        .unwrap()
        .matches("\"patch\"")
        .count();
    assert!(!call(
        &[
            "validity",
            "owner",
            "--seconds",
            "120",
            "--apply",
            "--expected-cluster-uid",
            "wrong",
            "--expected-instance-uid",
            "instance"
        ],
        "observe-only"
    )
    .status
    .success());
    assert_eq!(
        fs::read_to_string(&calls)
            .unwrap()
            .matches("\"patch\"")
            .count(),
        old
    );
    assert!(!call(&["validity", "owner", "--seconds", "120"], "manage")
        .status
        .success());
    assert_eq!(
        fs::read_to_string(&calls)
            .unwrap()
            .matches("\"patch\"")
            .count(),
        old
    );
    fs::remove_dir_all(dir).unwrap();
}
