"""Les services lances directement doivent s'importer avant toute session Spark."""
import subprocess
import sys


def test_stream_job_imports_without_spark_session():
    out = subprocess.run([sys.executable, "-c", "import processing.streaming.stream_job"], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
