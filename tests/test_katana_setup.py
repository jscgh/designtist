import unittest
from pathlib import Path


class KatanaSetupTests(unittest.TestCase):
    def test_pbs_launcher_requests_documented_resources_and_local_endpoint(self):
        script = Path("scripts/run_local_assistant_katana.pbs").read_text(encoding="utf-8")
        self.assertIn("#PBS -l select=1:ncpus=4:mem=32gb:ngpus=1", script)
        self.assertIn("#PBS -l walltime=12:00:00", script)
        self.assertIn("module load \"${ollama_module}\"", script)
        self.assertIn("ollama serve", script)
        self.assertIn("ollama show \"${model}\"", script)
        self.assertIn('ollama run "${model}" "Reply with OK."', script)
        self.assertIn('DESIGNTIST_LLM_BASE_URL="http://127.0.0.1:11434/v1"', script)
        self.assertIn('DESIGNTIST_LLM_API_KEY="ollama"', script)
        self.assertIn("/srv/scratch/${USER}/ollama/models", script)

    def test_pull_and_connection_helpers_exist(self):
        pull_script = Path("scripts/pull_ollama_model_katana.sh").read_text(encoding="utf-8")
        connection_script = Path("scripts/show_katana_connection.sh").read_text(encoding="utf-8")
        self.assertIn("safe_ollama", pull_script)
        self.assertIn("ollama pull", pull_script)
        self.assertIn("ollama list >/dev/null 2>&1", pull_script)
        self.assertIn("qstat -f", connection_script)
        self.assertIn("designtist.${job_id}.connection", connection_script)


if __name__ == "__main__":
    unittest.main()
