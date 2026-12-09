import os
import tempfile

# Isolate the database and file storage for the test run. Must run before lunara imports.
os.environ["LUNARA_DATA_DIR"] = tempfile.mkdtemp(prefix="lunara-test-")
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("GROQ_API_KEY", None)
