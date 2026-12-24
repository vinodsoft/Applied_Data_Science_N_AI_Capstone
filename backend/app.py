import os
import sys
from pathlib import Path

# Force CPU mode so ZeroGPU's fake cuda:0 never triggers torch._C._cuda_init()
os.environ["CUDA_VISIBLE_DEVICES"] = ""


ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src" 
DATA_DIR = ROOT_DIR / "data"
for p in (str(ROOT_DIR), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from huggingface_hub import HfApi, CommitScheduler, snapshot_download 

DATA_REPO_ID = "vinodsoft/legal-ai-data"
HF_TOKEN = os.environ.get("HF_TOKEN")

if HF_TOKEN:
    try:
        snapshot_download(
            repo_id=DATA_REPO_ID,
            repo_type="dataset",
            local_dir=str(DATA_DIR),
            token=HF_TOKEN,
        )
        print("Restored data/ from private HF Dataset.")
    except Exception as e:
        print(f"Skipping initial data restore (repo may be empty yet): {e}")

    # 2. Automatically back up data/ changes every 2 minutes in the background
    scheduler = CommitScheduler(
        repo_id=DATA_REPO_ID,
        repo_type="dataset",
        folder_path=DATA_DIR,
        every=2,
        token=HF_TOKEN,
        ignore_patterns=["*.tmp", "*.wal", "*.shm"],
    )
    
import spaces
import gradio as gr
from src.main import app as fastapi_app

@spaces.GPU
def dummy_gpu_task():
    return "GPU ready"

with gr.Blocks(title="Legal AI Backend") as demo:
    gr.Markdown(
        """
        # ⚖️ Legal AI Assistant Engine Gateway
        FastAPI backend is running. Visit `/docs` for Swagger API documentation.
        """
    )

if __name__ == "__main__":
    app, local_url, share_url = demo.launch(
        server_name="0.0.0.0",
        ssr_mode=False,
        prevent_thread_lock=True,
    )
    # 1. Insert all FastAPI routes (/docs, /openapi.json, /api/v1/...) BEFORE Gradio's catch-all route
    app.router.routes[:0] = fastapi_app.routes

    # 2. Share FastAPI's OpenAPI schema so /docs renders all your endpoints cleanly
    app.openapi = fastapi_app.openapi

    demo.block_thread()
