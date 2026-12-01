"""Demonstra AnalysisJobRunner.cancel (jobs.py:326-348) com banco e Genesys/LLM FALSOS (nada externo e tocado).
Cenario: o job J roda na instancia pod-B (heartbeat fresco). O pedido de cancelamento cai na instancia pod-A."""
import os, sys, contextlib, types
sys.path.insert(0, os.environ["GDA_SRC"])
os.environ["DATABASE_URL"] = "mssql+pyodbc://u:p@localhost/db?driver=ODBC+Driver+18+for+SQL+Server"  # so para criar o engine; nunca conecta
from datetime import timedelta
from app.config import Settings
from app.db.models import utcnow
import app.services.jobs as jobs

store = {"J": types.SimpleNamespace(job_id="J", status="running", stage="analyzing", report=None,
                                    owner_id="pod-B", heartbeat_at=utcnow(), params={}, error=None, finished_at=None)}
writes = []

@contextlib.contextmanager
def fake_scope():
    yield object()

def get_job(_s, job_id): return store.get(job_id)
def update_job(_s, job_id, **fields):
    writes.append((job_id, fields))
    for k, v in fields.items(): setattr(store[job_id], k, v)

jobs.session_scope = fake_scope
jobs.repo.get_job = get_job
jobs.repo.update_job = update_job

runner_a = jobs.AnalysisJobRunner(Settings(_env_file=None, instance_id="pod-A"), None, None, None)
print("instancia que recebe o cancel:", runner_a.instance_id, "| dono do job:", store["J"].owner_id,
      "| heartbeat ha", (utcnow() - store["J"].heartbeat_at).total_seconds(), "s")
print("is_active em pod-A (sinal em memoria):", runner_a.is_active("J"))
print("owned_by_live_instance (pod-B esta vivo):", runner_a._owned_by_live_instance(store["J"]))
ok = runner_a.cancel("J")
print("cancel() retornou:", ok)
print("escritas no banco:", writes)
print("status final no banco:", store["J"].status, "| stage:", store["J"].stage)
print("=> pod-B nao recebeu nenhum sinal: o _JobSignal dele nao foi tocado; a execucao continua e o status volta a 'completed' no fim.")

# Mesmo caso para pause (jobs.py:244-265): dono vivo em outra instancia
store["K"] = types.SimpleNamespace(job_id="K", status="running", stage="analyzing", report=None,
                                   owner_id="pod-B", heartbeat_at=utcnow(), params={}, error=None, finished_at=None)
print("pause() em pod-A de job vivo em pod-B:", runner_a.pause("K"), "| status:", store["K"].status)
