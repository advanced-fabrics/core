mod common;
use common::*;
use serde_json::{json, Value};
fn run(o: &Opt) -> Result<Value> {
    let command = o.args.first().ok_or("command required")?.as_str();
    let service = if o.get("service").is_empty() {
        "advanced-fabric-observation-api"
    } else {
        o.get("service")
    };
    if !dns(service, false) {
        return Err("invalid service".into());
    }
    let port = if o.get("port").is_empty() {
        8080
    } else {
        number(o, "port", 1, 65535)?
    };
    let mut path = match command {
        "status" => "/healthz".to_string(),
        "subjects" => "/api/v1/subjects".into(),
        "relationships" => "/api/v1/relationships".into(),
        "episodes" => "/api/v1/episodes".into(),
        "snapshot" | "validity" => String::new(),
        _ => return Err("unsupported command".into()),
    };
    if command == "subjects" {
        match o.get("kind") {
            "" | "Node" => (),
            "Service" => path += "?kind=Service",
            _ => return Err("unsupported kind".into()),
        }
    }
    if command == "snapshot" {
        if o.args.len() != 3
            || !["Node", "Service"].contains(&o.args[1].as_str())
            || !dns(&o.args[2], o.args[1] == "Node")
        {
            return Err("invalid snapshot subject".into());
        }
        path = if o.args[1] == "Service" {
            if !dns(o.get("subject-namespace"), false) {
                return Err("Service snapshots require --subject-namespace".into());
            }
            format!(
                "/api/v1/subjects/service/{}/{}/snapshot",
                o.get("subject-namespace"),
                o.args[2]
            )
        } else {
            format!("/api/v1/subjects/node/{}/snapshot", o.args[2])
        }
    } else if command != "validity" && o.args.len() != 1 {
        return Err("unexpected arguments".into());
    }
    let seconds = if command == "validity" {
        if o.args.len() != 2 || !dns(&o.args[1], true) {
            return Err("invalid instance name".into());
        }
        o.require(&["expected-cluster-uid", "expected-instance-uid"])?;
        number(o, "seconds", 30, 3600)?
    } else {
        if o.apply {
            return Err("apply only supports validity".into());
        }
        0
    };
    let cluster = o.cluster()?;
    if command == "validity" {
        let resource = "advancedfabric.networking.advfab.org";
        let current = o.get_object(resource, &o.args[1], false)?;
        if current["spec"]["mode"] != "observe-only" || current["spec"]["applyEnabled"] == true {
            return Err("only observe-only instances with applyEnabled=false are supported".into());
        }
        let uid = text(&current["metadata"]["uid"])?;
        o.fence("expected-cluster-uid", &cluster)?;
        o.fence("expected-instance-uid", uid)?;
        let patch = json!({"metadata":{"uid":uid,"resourceVersion":text(&current["metadata"]["resourceVersion"])?},"spec":{"componentAPI":{"validitySeconds":seconds}}});
        let changed = o.patch(resource, &o.args[1], false, &patch)?;
        if changed["metadata"]["uid"] != uid
            || changed["spec"]["componentAPI"]["validitySeconds"] != seconds
        {
            return Err("readback differs from accepted edit".into());
        }
        return Ok(
            json!({"version":1,"clusterUID":cluster,"instanceUID":uid,"command":command,"mode":"observe-only","delivery":if o.apply{"applied"}else{"server-dry-run"},"patch":patch,"observedSpec":changed["spec"],"functionalVerification":"unverified"}),
        );
    }
    let body = o.kube(&[
        "get".into(),
        "--raw".into(),
        format!(
            "/api/v1/namespaces/{}/services/{}:{}/proxy{}",
            o.get("namespace"),
            service,
            port,
            path
        ),
    ])?;
    Ok(
        json!({"version":1,"clusterUID":cluster,"context":o.get("context"),"namespace":o.get("namespace"),"command":command,"mode":"observe-only","observation":body}),
    )
}
fn main() {
    finish("fabricctl","{status|subjects|snapshot KIND NAME|relationships|episodes|validity INSTANCE --seconds N} [--apply --expected-cluster-uid UID --expected-instance-uid UID]\nObserve-only; validity edits evidence freshness, never routes. advfab is a compatible binary alias.",&["kubeconfig","context","namespace","service","port","receipt","kind","subject-namespace","seconds","expected-cluster-uid","expected-instance-uid"],run)
}
