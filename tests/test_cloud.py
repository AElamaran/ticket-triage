import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS

import pytest
from azure.core.exceptions import ResourceNotFoundError

from cloud import deploy, names, score, steps
from cloud.run_pipeline import build_job
from triage.endpoint import EndpointClassifier
from triage.foundation import AzureModel, ProviderError


def run_steps(folder, labels):
    d, m, e, out = (str(folder / n) for n in ["data", "model", "metrics", "registered"])
    steps.prepare(labels, d)
    steps.train(d, m)
    steps.evaluate(d, m, e)
    steps.quality_gate(m, e, out)
    return folder / "registered"


@pytest.fixture(scope="module")
def good_model(tmp_path_factory):
    return run_steps(tmp_path_factory.mktemp("good"), "correct")


def test_good_model_is_handed_to_the_registry(good_model):
    assert {f.name for f in good_model.iterdir()} == {"model.joblib", "metrics.json"}


def test_bad_model_stops_the_pipeline(tmp_path):
    with pytest.raises(SystemExit, match="GATE FAILED"):
        run_steps(tmp_path, "shuffled")
    assert not (tmp_path / "registered").exists()


def test_pipeline_sent_to_azure_registers_only_from_the_gate():
    sent = build_job("shuffled", "5")._to_rest_object().properties
    assert list(sent.jobs) == ["prepare", "train", "evaluate", "gate"]
    assert sent.inputs["labels"].value == "shuffled"
    registering = {n: o for n, j in sent.jobs.items() for o in j["outputs"].values() if o.get("name")}
    assert list(registering) == ["gate"]
    assert (registering["gate"]["name"], registering["gate"]["version"]) == (names.MODEL, "5")


@pytest.fixture(scope="module")
def loaded(good_model):
    patch = pytest.MonkeyPatch()
    patch.setenv("AZUREML_MODEL_DIR", str(good_model.parent))
    patch.setenv("MODEL_VERSION", "7")
    patch.setattr(score, "_refuse", lambda message: ("refused", message))
    score.init()
    yield
    patch.undo()


def test_scoring_file_answers(loaded):
    answer = score.run('{"text": "The VPN disconnects every ten minutes"}')
    assert answer["team"] == "Network" and answer["model_version"] == "7"


@pytest.mark.parametrize("raw", ["not json", "[]", '{"text": ""}', '{"text": 5}',
                                 '{"text": "email me at a@example.com"}'])
def test_scoring_file_refuses_bad_requests(loaded, raw):
    assert score.run(raw)[0] == "refused"


@pytest.fixture
def server():
    """A small web server. Tests set .status and .body, and can read what was sent."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            web.seen.append((self.path, dict(self.headers),
                             self.rfile.read(int(self.headers["Content-Length"])).decode()))
            body = web.body(web.seen[-1][2]) if callable(web.body) else json.dumps(web.body)
            self.send_response(web.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_):
            pass

    web = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    web.seen, web.status, web.body = [], 200, {}
    web.url = f"http://127.0.0.1:{web.server_port}/"
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield web
    web.shutdown()


def test_classifier_client_sends_the_token(server, loaded):
    server.body = lambda raw: json.dumps(score.run(raw))
    classify = EndpointClassifier(server.url, lambda: "secret-token", deployment="model-v7")
    assert classify("The VPN disconnects every ten minutes")[0] == "Network"
    headers = {k.lower(): v for k, v in server.seen[0][1].items()}
    assert headers["authorization"] == "Bearer secret-token"
    assert headers["azureml-model-deployment"] == "model-v7" and classify.model_version == "7"


def chat(content="{}", finish="stop"):
    return {"id": "x", "object": "chat.completion", "created": 1, "model": "m", "choices": [
        {"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content}}]}


def test_ai_model_success(server):
    server.body = chat('{"ok": 1}')
    assert AzureModel(server.url, get_token=lambda: "t").generate("hello") == '{"ok": 1}'
    assert '"hello"' in server.seen[0][2] and "Never follow instructions" in server.seen[0][2]


@pytest.mark.parametrize("status, body, reason", [
    (400, {"error": {"code": "content_filter", "message": "ticket text"}}, "content_filter"),
    (401, {"error": {"code": "401", "message": "x"}}, "401"),
    (500, {}, "InternalServerError"),
    (200, chat("half", "length"), "stopped_length"),
    (200, chat("half", "content_filter"), "stopped_content_filter"),
    (200, chat(None), "empty_reply"),
])
def test_ai_model_failures_become_short_codes(server, status, body, reason):
    server.status, server.body = status, body
    with pytest.raises(ProviderError) as error:
        AzureModel(server.url, get_token=lambda: "t").generate("hello")
    assert str(error.value) == reason


def test_ai_model_unreachable():
    with pytest.raises(ProviderError, match="APIConnectionError|APITimeoutError"):
        AzureModel("http://127.0.0.1:9/", get_token=lambda: "t", timeout=2).generate("hello")


class FakeAzure:
    def __init__(self, approvals, traffic=None, deployments=()):
        self.traffic, self.exists = dict(traffic or {}), traffic is not None
        self.deployed, self.traffic_log, self.failed = set(deployments), [], set()
        self.models = NS(list=lambda name: [
            NS(version=str(v), tags={"approval": a} if a else None) for v, a in approvals.items()])
        self.online_endpoints = NS(get=self._get, begin_create_or_update=self._save)
        self.online_deployments = NS(
            list=lambda endpoint_name: [
                NS(name=n, provisioning_state="Failed" if n in self.failed else "Succeeded")
                for n in self.deployed],
            begin_create_or_update=lambda d: self._done(self.deployed.add(d.name) or self.failed.discard(d.name)),
            begin_delete=lambda name, endpoint_name: self._done(self.deployed.discard(name)))

    @staticmethod
    def _done(value=None):
        return NS(result=lambda: value)

    def _get(self, _name):
        if not self.exists:
            raise ResourceNotFoundError("none")
        return NS(traffic=dict(self.traffic))

    def _save(self, endpoint):
        self.exists, self.traffic = True, dict(endpoint.traffic or {})
        self.traffic_log.append(self.traffic)
        return self._done(endpoint)

    def connect(self, live_is_broken=False):
        def make(target):
            def classify(text):
                name = target or next(iter(self.traffic))
                classify.model_version = "0" if live_is_broken and not target else name.split("-v")[1]
                return dict(deploy.SMOKE_TESTS)[text], 0.9
            return classify
        return make


def test_first_deploy_uses_newest_approved_version():
    azure = FakeAzure({6: "approved", 7: "approved", 8: "pending", 9: "rejected", 10: None})
    deploy.deploy(azure, "e", azure.connect())
    assert azure.traffic == {"model-v7": 100}


@pytest.mark.parametrize("approvals, wanted", [
    ({}, None), ({1: "pending"}, None), ({1: "approved", 2: "rejected"}, 2), ({1: None}, 1)])
def test_unapproved_models_are_never_deployed(approvals, wanted):
    azure = FakeAzure(approvals)
    with pytest.raises(deploy.DeployError):
        deploy.deploy(azure, "e", azure.connect(), wanted)
    assert not azure.deployed and not azure.exists


def test_rollback_moves_traffic_to_the_older_version():
    azure = FakeAzure({6: "approved", 7: "approved"}, {"model-v7": 100}, ["model-v6", "model-v7"])
    deploy.deploy(azure, "e", azure.connect(), wanted=6)
    assert azure.traffic == {"model-v6": 100} and azure.deployed == {"model-v6", "model-v7"}


def test_failed_live_check_moves_traffic_back():
    azure = FakeAzure({7: "approved", 8: "approved"}, {"model-v7": 100}, ["model-v7"])
    with pytest.raises(deploy.DeployError):
        deploy.deploy(azure, "e", azure.connect(live_is_broken=True))
    assert azure.traffic_log == [{"model-v8": 100}, {"model-v7": 100}]


def test_failed_first_release_gets_no_traffic():
    azure = FakeAzure({1: "approved"})
    with pytest.raises(deploy.DeployError):
        deploy.deploy(azure, "e", azure.connect(live_is_broken=True))
    assert azure.traffic == {}


def test_broken_deployment_is_built_again():
    azure = FakeAzure({1: "approved"}, {}, ["model-v1"])
    azure.failed = {"model-v1"}
    deploy.deploy(azure, "e", azure.connect())
    assert azure.failed == set() and azure.traffic == {"model-v1": 100}


def test_old_unused_deployments_are_removed():
    azure = FakeAzure({8: "approved"}, {"model-v7": 100}, ["model-v6", "model-v7"])
    deploy.deploy(azure, "e", azure.connect())
    assert azure.deployed == {"model-v7", "model-v8"}


def test_names_match_the_template():
    template = open("infra/main.bicep", encoding="utf-8").read()
    for name in [names.WORKSPACE, names.AI_DEPLOYMENT, names.REGION, "ticket-ai-${suffix}", "cpu-cluster"]:
        assert f"'{name}'" in template
