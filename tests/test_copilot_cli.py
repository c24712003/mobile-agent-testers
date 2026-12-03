"""Tests for GitHub Copilot CLI support (scripts/run_llm.sh, agent_status.py, workflow wiring)."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import agent_status  # noqa: E402

SECRET_TEXT = "Settings: the device name is cut to 'Secret C...'"


def make_fake_bin(directory: Path, name: str, out_file: Path) -> Path:
    """Creates an executable stub that records argv as JSON lines."""
    bin_path = directory / name
    bin_path.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        f"with open({str(out_file)!r}, 'w', encoding='utf-8') as f:\n"
        "    json.dump({'argv': sys.argv[1:], 'env_has_copilot_token': bool(os.environ.get('COPILOT_GITHUB_TOKEN'))}, f)\n",
        encoding="utf-8",
    )
    bin_path.chmod(bin_path.stat().st_mode | stat.S_IXUSR)
    return bin_path


class RunLlmScript(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        self.recorded = self.tmp / "recorded.json"

    def run_wrapper(self, args, env_extra=None):
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_", "LLM_", "COPILOT_", "AGENT_CLI", "GITHUB_"))
            and k != "MODEL"
        }
        clean_env["PATH"] = f"{self.bin_dir}:{os.environ['PATH']}"
        if env_extra:
            clean_env.update(env_extra)
        return subprocess.run(
            ["bash", str(ROOT / "scripts/run_llm.sh"), *args],
            env=clean_env,
            capture_output=True,
            text=True,
        )

    def test_copilot_cli_builds_expected_arguments_and_maps_model_alias(self):
        make_fake_bin(self.bin_dir, "copilot", self.recorded)
        proc = self.run_wrapper(
            [
                "-p", "Read AGENT_BRIEF.md",
                "--model", "sonnet",
                "--max-turns", "400",
                "--tools", "Bash,Read,Write,Edit",
                "--allowedTools", "Bash(adb:*)",
            ],
            env_extra={
                "AGENT_CLI": "copilot",
                "COPILOT_GITHUB_TOKEN": "github_pat_test_123",
                "COPILOT_MAX_AI_CREDITS": "25",
            },
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(self.recorded.read_text(encoding="utf-8"))
        argv = data["argv"]
        self.assertIn("-p", argv)
        self.assertEqual(argv[argv.index("-p") + 1], "Read AGENT_BRIEF.md")
        self.assertEqual(argv[argv.index("--model") + 1], "claude-sonnet-4.6")
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(argv[argv.index("--stream") + 1], "off")
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "25")
        self.assertIn("--allow-all-tools", argv)
        self.assertIn("--disable-builtin-mcps", argv)
        self.assertIn("--no-ask-user", argv)
        self.assertIn("--no-auto-update", argv)
        self.assertTrue(any(a.startswith("--secret-env-vars=") for a in argv), argv)
        self.assertTrue(data["env_has_copilot_token"])

    def test_copilot_cli_keeps_explicit_model_names(self):
        make_fake_bin(self.bin_dir, "copilot", self.recorded)
        for model_in, expected in (
            ("haiku", "claude-haiku-4.5"),
            ("opus", "claude-opus-4.6"),
            ("gpt-5.4", "gpt-5.4"),
            ("auto", "auto"),
        ):
            with self.subTest(model=model_in):
                proc = self.run_wrapper(
                    ["-p", "hi", "--model", model_in, "--max-turns", "10", "--tools", "Bash"],
                    env_extra={"AGENT_CLI": "copilot", "COPILOT_GITHUB_TOKEN": "tok"},
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                argv = json.loads(self.recorded.read_text(encoding="utf-8"))["argv"]
                self.assertEqual(argv[argv.index("--model") + 1], expected)

    def test_copilot_cli_requires_token_on_github_actions(self):
        make_fake_bin(self.bin_dir, "copilot", self.recorded)
        proc = self.run_wrapper(
            ["-p", "hi", "--model", "sonnet", "--max-turns", "10", "--tools", "Bash"],
            env_extra={"AGENT_CLI": "copilot", "GITHUB_ACTIONS": "true"},
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("COPILOT_GITHUB_TOKEN", proc.stderr)

    def test_claude_cli_default_preserves_original_flags(self):
        make_fake_bin(self.bin_dir, "claude", self.recorded)
        proc = self.run_wrapper(
            [
                "-p", "Read AGENT_BRIEF.md",
                "--model", "sonnet",
                "--max-turns", "400",
                "--tools", "Bash,Read,Write,Edit",
                "--allowedTools", "Bash(adb:*)",
            ],
            env_extra={"AGENT_CLI": "claude"},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        argv = json.loads(self.recorded.read_text(encoding="utf-8"))["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--max-turns") + 1], "400")
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(argv[argv.index("--tools") + 1], "Bash,Read,Write,Edit")
        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Bash(adb:*)")

    def test_unknown_agent_cli_fails(self):
        proc = self.run_wrapper(
            ["-p", "hi", "--model", "sonnet", "--max-turns", "10", "--tools", "Bash"],
            env_extra={"AGENT_CLI": "unknown_cli"},
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("AGENT_CLI", proc.stderr)


class CopilotAgentStatus(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.out = self.dir / "agent-output.json"
        self.err = self.dir / "agent-errors.txt"

    def write_jsonl(self, events, errors=""):
        self.out.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        self.err.write_text(errors, encoding="utf-8")
        return agent_status.classify(self.out, self.err)

    def test_copilot_jsonl_finished_with_turns_and_premium_requests(self):
        events = [
            {"type": "assistant.turn_start", "data": {"turnId": "0"}},
            {"type": "assistant.message", "data": {"content": SECRET_TEXT}},
            {"type": "assistant.turn_start", "data": {"turnId": "1"}},
            {
                "type": "result",
                "exitCode": 0,
                "usage": {"premiumRequests": 0.33, "totalApiDurationMs": 1793},
            },
        ]
        status, details = self.write_jsonl(events)
        self.assertEqual(status, "finished")
        self.assertEqual(details.get("num_turns"), 2)
        self.assertAlmostEqual(details.get("premium_requests"), 0.33)
        self.assertEqual(agent_status.describe(status, details), "finished (2 turns, 0.33 premium)")

    def test_copilot_jsonl_nonzero_exit_auth_error_and_secret_name(self):
        events = [{"type": "result", "exitCode": 1, "usage": {"premiumRequests": 0}}]
        status, _ = self.write_jsonl(events, errors="Error: Not authenticated. Set COPILOT_GITHUB_TOKEN.")
        self.assertEqual(status, "auth")

        summary = self.dir / "summary.md"
        env = {k: v for k, v in os.environ.items() if k not in ("LLM_BASE_URL", "ANTHROPIC_API_KEY")}
        env.update({"GITHUB_ACTIONS": "true", "AGENT_CLI": "copilot", "GITHUB_STEP_SUMMARY": str(summary)})
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/agent_status.py"), str(self.out), str(self.err), "anna"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("gh secret set COPILOT_GITHUB_TOKEN", proc.stdout)
        self.assertNotIn("Secret", proc.stdout + summary.read_text(encoding="utf-8"))

    def test_copilot_jsonl_ai_credits_exhausted(self):
        events = [{"type": "result", "exitCode": 1}]
        status, _ = self.write_jsonl(events, errors="Error: max AI credits exceeded for this session")
        self.assertEqual(status, "usage_limit")


class CopilotWiring(unittest.TestCase):
    def test_all_platform_runners_use_run_llm(self):
        for runner in ("scripts/android/run_agent.sh", "scripts/ios/run_agent.sh", "scripts/web/run_agent.sh"):
            text = (ROOT / runner).read_text(encoding="utf-8")
            self.assertIn("scripts/run_llm.sh", text, runner)

    def test_workflow_supports_copilot_cli_and_token(self):
        wf = (ROOT / ".github/workflows/agent-testers.yml").read_text(encoding="utf-8")
        self.assertIn("AGENT_CLI:", wf)
        self.assertIn("@github/copilot", wf)
        self.assertIn("COPILOT_GITHUB_TOKEN", wf)
        # GitHub Actions limits workflow_dispatch to at most 25 inputs
        in_inputs = False
        input_count = 0
        for line in wf.splitlines():
            if line.strip() == "inputs:":
                in_inputs = True
                continue
            if in_inputs:
                if line and not line.startswith(" "):
                    break
                if line.startswith("      ") and not line.startswith("       ") and line.rstrip().endswith(":"):
                    input_count += 1
        self.assertLessEqual(input_count, 25, f"workflow_dispatch has {input_count} inputs (GitHub max is 25)")

    def test_meapp_zh_personas_brief_and_launcher_exist(self):
        personas = json.loads((ROOT / "personas.json").read_text(encoding="utf-8"))
        by_id = {p["id"]: p for p in personas}
        expected_ids = (
            "meapp_tw_std",
            "meapp_tw_large",
            "meapp_tw_dark",
            "meapp_cn_std",
            "meapp_cn_large",
            "meapp_tw_tablet",
        )
        for pid in expected_ids:
            self.assertIn(pid, by_id, f"missing MEAPP persona {pid}")
            self.assertEqual(by_id[pid]["platform"], "android")
        self.assertEqual(by_id["meapp_tw_std"]["locale"], "zh-TW")
        self.assertEqual(by_id["meapp_cn_std"]["locale"], "zh-CN")

        brief = (ROOT / "briefs/meapp.md").read_text(encoding="utf-8")
        self.assertIn("no login", brief.lower())
        self.assertIn("bluetooth", brief.lower())

        launcher = (ROOT / "scripts/run_meapp.sh").read_text(encoding="utf-8")
        self.assertIn("mai-code-2", launcher)
        self.assertIn("briefs/meapp.md", launcher)
        self.assertIn("meapp_tw_std", launcher)
        self.assertIn("meapp_cn_std", launcher)

    def test_meapp_one_click_workflow_and_guide_exist(self):
        wf = (ROOT / ".github/workflows/meapp-testers.yml").read_text(encoding="utf-8")
        self.assertIn("MEAPP testers", wf)
        self.assertIn("mai-code-2", wf)
        self.assertIn("briefs/meapp.md", wf)
        self.assertIn("Etubel/MEAPP", wf)
        self.assertIn("actions: write", wf)
        self.assertIn("agent-testers.yml", wf)

        guide = (ROOT / "MEAPP_GUIDE.md").read_text(encoding="utf-8")
        self.assertIn("mai-code-2", guide)
        self.assertIn("collect.sh", guide)
        self.assertIn("dashboard.py", guide)
        self.assertIn("run_meapp.sh", guide)


if __name__ == "__main__":
    unittest.main()
