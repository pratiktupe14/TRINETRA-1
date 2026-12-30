from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import sys
import os
import json
import threading
from loguru import logger

# Add src to Python path so shield_rca can be imported globally
src_path = os.path.join(os.path.dirname(__file__), '..', '..', 'src')
sys.path.append(src_path)
from api.routes import router as api_router
from api.predict_routes import router as predict_router
from api.monitor_routes import router as monitor_router
from api.incident_routes import router as incident_router
from api.correlation_routes import router as correlation_router
from api.dashboard_routes import router as dashboard_router
from api.cyberheal_v42_routes import router as cyberheal_v42_router
from api.research_routes import router as research_router
from api.shadow_routes import router as shadow_router
from api.endpoint_routes import endpoint_router
from api.malware_routes import malware_router
from api.firewall_routes import firewall_router
from api.code_security_routes import code_security_router
from api.system_recovery_routes import system_recovery_router
from api.containment_routes import containment_router
from api.backup_recovery_routes import backup_recovery_router
from api.action_world_model_routes import action_world_model_router
from api.cyberheal_v2_routes import cyberheal_v2_router
from api.v3_foundation_routes import v3_foundation_router
from api.v3_storage_routes import v3_storage_router
from api.v3_data_engineering_routes import v3_data_engineering_router
from api.v3_vulnerability_routes import v3_vulnerability_router
from api.v3_threat_intelligence_routes import v3_threat_intel_router
from api.v3_knowledge_graph_routes import v3_knowledge_graph_router
from api.v3_detection_routes import v3_detection_router
from api.v3_endpoint_intelligence_routes import v3_endpoint_intel_router
from api.v3_network_intelligence_routes import v3_network_intel_router
from api.v3_identity_intelligence_routes import v3_identity_intel_router
from api.v3_anomaly_intelligence_routes import v3_anomaly_intel_router
from api.v3_incident_intelligence_routes import v3_incident_intel_router
from api.v3_predictive_world_model_routes import v3_pwm_router
from api.v3_action_world_model_routes import v3_acwm_router
from api.v3_cyberheal_orchestration_routes import v3_cho_router
from api.v3_predictive_intelligence_routes import v3_upi_router
from api.v3_application_recovery_routes import v3_ar_router
from api.v3_backup_recovery_routes import v3_bdr_router
from api.v3_source_code_intel_routes import v3_sci_router
from api.v3_endpoint_protection_routes import v3_epr_router
from api.v3_identity_governance_routes import v3_igv_router
from api.v3_digital_twin_routes import v3_udt_router
from api.v3_model_governance_routes import v3_mlg_router
from api.v3_validation_lab_routes import v3_lab_router
from api.ingestion import ingestor

@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    ingestor.start_polling()
    _pipeline_state_path = os.getenv("TRINETRA_PIPELINE_STATE_PATH", "").strip() or "pipeline_state.json"
    if os.path.exists(_pipeline_state_path):
        try:
            with open(_pipeline_state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                incident_id = data.get("incident_id")
                step = str(data.get("current_step") or "").upper()
                inc_status = str(data.get("status") or "").upper()
                terminal_or_paused = {
                    "COMPLETED",
                    "PENDING_APPROVAL",
                    "RESOLVED",
                    "RESOLVED_SIMULATED",
                    "REJECTED",
                    "REJECTED_BY_HUMAN",
                    "BLOCKED_BY_GUARDIAN",
                    "ROLLED_BACK_SIMULATED",
                    "CLOSED_WITH_LIMITATIONS",
                    "SUPPRESSED",
                    "ESCALATED",
                    "ESCALATED_FINAL",
                }
                if incident_id and step not in terminal_or_paused and inc_status not in terminal_or_paused:
                    logger.warning(f"[RECOVERY] Found interrupted job for {incident_id}. Resuming...")
                    from api.ingestion import run_pipeline_thread
                    threading.Thread(target=run_pipeline_thread, args=(incident_id,), daemon=True).start()
                elif incident_id:
                    logger.info(f"[RECOVERY] Skipping checkpoint {incident_id} already in status={inc_status}, step={step}.")
        except Exception as e:
            logger.error(f"Recovery failed: {e}")
    try:
        yield
    finally:
        try:
            from shield_rca.streaming import live_monitoring_service
            live_monitoring_service.stop_monitoring()
        except Exception:
            pass
        try:
            from shield_rca.v3.infrastructure.runtime import get_v3_runtime
            get_v3_runtime().shutdown()
        except Exception:
            pass


app = FastAPI(
    title="CyberHeal AI Backend API",
    description="FastAPI Backend for CyberHeal AI multi-agent pipeline",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS for the frontend
from api.security import (
    SecurityBoundaryMiddleware,
    configure_app_security_and_health,
    get_allowed_cors_origins,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-TRINETRA-Token", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(SecurityBoundaryMiddleware)
configure_app_security_and_health(app)

# Include our routes (cyberheal_v42_router before incident_router so static /incidents/filter precedes /{incident_id})
app.include_router(api_router)
app.include_router(predict_router)
app.include_router(monitor_router)
app.include_router(cyberheal_v42_router)
app.include_router(incident_router)
app.include_router(correlation_router)
app.include_router(dashboard_router)
app.include_router(research_router)
app.include_router(shadow_router)
app.include_router(endpoint_router)
app.include_router(malware_router)
app.include_router(firewall_router)
app.include_router(code_security_router)
app.include_router(system_recovery_router)
app.include_router(containment_router)
app.include_router(backup_recovery_router)
app.include_router(action_world_model_router)
app.include_router(cyberheal_v2_router)
app.include_router(v3_foundation_router)
app.include_router(v3_storage_router)
app.include_router(v3_data_engineering_router)
app.include_router(v3_vulnerability_router)
app.include_router(v3_threat_intel_router)
app.include_router(v3_knowledge_graph_router)
app.include_router(v3_detection_router)
app.include_router(v3_endpoint_intel_router)
app.include_router(v3_network_intel_router)
app.include_router(v3_identity_intel_router)
app.include_router(v3_anomaly_intel_router)
app.include_router(v3_incident_intel_router)
app.include_router(v3_pwm_router)
app.include_router(v3_acwm_router)
app.include_router(v3_cho_router)
app.include_router(v3_upi_router)
app.include_router(v3_ar_router)
app.include_router(v3_bdr_router)
app.include_router(v3_sci_router)
app.include_router(v3_epr_router)
app.include_router(v3_igv_router)
app.include_router(v3_udt_router)
app.include_router(v3_mlg_router)
app.include_router(v3_lab_router)

@app.get("/")
async def root():
    return {"message": "Welcome to CyberHeal AI Backend API. Go to /docs for the interactive documentation."}

