import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "scripts" / "polling_harness.c"
EXAMPLE = ROOT / "examples" / "polling" / "main" / "main.c"
EMPTY_HEADERS = ("freertos/FreeRTOS.h", "freertos/task.h", "esp_log.h", "nvs_flash.h", "wifi_connect.h")
ESP_ERR = """#pragma once
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1
"""


class PollingExampleTest(unittest.TestCase):
    def build(self, directory: str) -> str:
        source = Path(directory, "main.c")
        source.write_text(EXAMPLE.read_text())
        for name in EMPTY_HEADERS:
            header = Path(directory, name)
            header.parent.mkdir(exist_ok=True)
            header.touch()
        Path(directory, "esp_err.h").write_text(ESP_ERR)
        program = str(Path(directory, "trial"))
        subprocess.run(
            ["gcc", "-std=gnu11", f"-I{directory}", f"-I{ROOT / 'simpleota' / 'include'}",
             f'-DEXAMPLE="{source}"', str(HARNESS), "-o", program],
            check=True,
        )
        return program

    def test_keeps_only_an_update_that_checked_in(self):
        with tempfile.TemporaryDirectory() as directory:
            program = self.build(directory)
            for answer in ("offer", "idle"):
                with self.subTest(answer=answer):
                    result = subprocess.run([program, answer], capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
