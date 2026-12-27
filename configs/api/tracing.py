import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
import re
from loguru import logger
import os
from dotenv import load_dotenv

load_dotenv()

_TRACE_ID_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ENABLE_OMIUM_CLOUD = os.getenv("TRINETRA_ENABLE_OMIUM_CLOUD", "false").strip().lower() in ("true", "1", "yes")
_OFFLINE_ONLY = os.getenv("TRINETRA_OFFLINE_ONLY", "true").strip().lower() in ("true", "1", "yes")
_omium_api_key = os.getenv("OMIUM_API_KEY", "").strip()

class OmiumTracer:
    def __init__(self, trace_dir=None):
        import os as _os
        resolved_dir = trace_dir or _os.getenv("TRINETRA_TRACE_DIR", "").strip() or "traces"
        self.trace_dir = Path(resolved_dir).resolve()
        self.trace_dir.mkdir(parents=True, exist_ok=True)
    
    def trace_step(self, incident_id, step_name, input_data, output_data, parent_step=None):
        safe_id = _TRACE_ID_SAFE_RE.sub("_", str(incident_id or "unknown")).strip("._")[:80] or "unknown"
        file_path = (self.trace_dir / f"{safe_id}_trace.json").resolve()
        if self.trace_dir not in file_path.parents:
            raise ValueError("Invalid trace identifier path")
        traces = []
        if file_path.exists():
            try:
                traces = json.loads(file_path.read_text(encoding="utf-8"))
            except Exception:
                traces = []
        
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        trace = {
            "step": step_name,
            "input": input_data,
            "output": output_data,
            "timestamp": now_iso,
            "parent": parent_step,
            "incident_id": str(incident_id)
        }
        traces.append(trace)
        
        tmp_path = file_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(traces, indent=2), encoding="utf-8")
        os.replace(tmp_path, file_path)
            
        logger.debug(f"[Omium] Local trace recorded for {step_name}")
        
        if not (_ENABLE_OMIUM_CLOUD and not _OFFLINE_ONLY and _omium_api_key):
            return

        # Explicit opt-in online Omium cloud trace dispatch (disabled in offline mode)
        try:
            import requests
            import hashlib
            
            def get_deterministic_id(i_id, s_name):
                h = hashlib.md5(f"{i_id}_{s_name}".encode()).hexdigest()
                return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"
            
            span_id = get_deterministic_id(incident_id, step_name)
            p_span_id = get_deterministic_id(incident_id, parent_step) if parent_step else None
            
            current_span_type = "workflow" if parent_step is None else "step"
            
            payload = {
                "project": "default",
                "execution_id": incident_id,
                "spans": [
                    {
                        "span_id": span_id,
                        "trace_id": incident_id,
                        "parent_span_id": p_span_id,
                        "name": step_name,
                        "service_name": "cyberheal",
                        "start_time": trace["timestamp"],
                        "status": "ok",
                        "attributes": {
                            "span_type": current_span_type,
                            "workflow_id": "cyberheal_rca",
                            "input": input_data,
                            "output": output_data
                        },
                        "events": []
                    }
                ],
                "sdk_version": "0.4.1",
                "metadata": {
                    "workflow_id": "cyberheal_rca",
                    "trace_id": incident_id,
                }
            }
            
            response = requests.post(
                "https://api.omium.ai/api/v1/traces/ingest",
                json=payload,
                headers={"X-API-Key": _omium_api_key},
                timeout=5
            )
            
            if response.status_code >= 400:
                logger.debug(f"[Omium] API response: {response.status_code}")
            else:
                logger.debug(f"[Omium] API Trace sent successfully for {step_name}")
                
        except Exception as e:
            logger.debug(f"[Omium] Trace dispatch notice: {e}")

omium_tracer = OmiumTracer()
