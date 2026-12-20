import os
import sys
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"  # unit tests are offline

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingestion import dataset_generator, processing  # noqa: E402
from config import PROCESSED, RAW  # noqa: E402

if not (RAW / "documents.jsonl").exists():
    dataset_generator.main()
if not (PROCESSED / "chunks.jsonl").exists():
    processing.save_chunks(processing.build_chunks())
