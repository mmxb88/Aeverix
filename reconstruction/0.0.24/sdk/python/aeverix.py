"""Private reconstructed SDK: execute a trusted native AEVRIX CLI, no shell."""
import math
import subprocess
from pathlib import Path

ENGINES = ('reference', 'bytecode', 'isolated-reference', 'isolated-bytecode')
MAX_BYTES = 65536

class AevrixError(RuntimeError):
    pass

class Client:
    def __init__(self, executable, timeout=5):
        self.executable = str(Path(executable).resolve(strict=True))
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 60:
            raise ValueError('timeout must be between 0 and 60 seconds')
        self.timeout = timeout

    def run(self, code, *, engine='bytecode', budget=10000, allow_emit=False, output_bytes=MAX_BYTES, list_elements=4096):
        if type(allow_emit) is not bool: raise ValueError('allow_emit must be boolean')
        if type(output_bytes) is not int or not 0 <= output_bytes <= MAX_BYTES or type(list_elements) is not int or not 0 <= list_elements <= 4096:
            raise ValueError("invalid output or list budget")
        if not isinstance(code, str):
            raise ValueError('code must be text')
        source = code.encode('utf-8', errors='strict')
        if len(source) > MAX_BYTES or type(budget) is not int or not 1 <= budget <= 10000 or engine not in ENGINES:
            raise ValueError('invalid source, engine or budget')
        try:
            p = subprocess.run([self.executable, '-stdin', '-engine', engine, '-budget', str(budget), '-output-bytes', str(output_bytes), '-list-elements', str(list_elements)] + (['-allow-emit'] if allow_emit else []), input=source, capture_output=True, timeout=self.timeout, shell=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise AevrixError('native execution failed or timed out') from e
        if p.returncode or len(p.stdout) > output_bytes or p.stderr:
            raise AevrixError(p.stderr[:1024].decode('utf-8', 'replace') or 'native execution failed')
        return p.stdout
