"""Private reconstructed SDK: execute a trusted native AEVRIX CLI, no shell."""
import base64
import json
import math
import re
import subprocess
from pathlib import Path

ENGINES = ('reference', 'bytecode', 'auto', 'isolated-reference', 'isolated-bytecode')
MAX_BYTES = 65536
MAX_JSON = 4 * 1024 * 1024

class AevrixError(RuntimeError):
    pass

def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON field')
        result[key] = value
    return result

def _int64(value):
    if not isinstance(value, str) or len(value) > 20 or not re.fullmatch(r'0|-?[1-9][0-9]*', value):
        raise ValueError('invalid int64')
    n = int(value)
    if not -(1 << 63) <= n < (1 << 63):
        raise ValueError('int64 range')
    return n

def _decode_report(raw, budget):
    try:
        if len(raw) > MAX_JSON:
            raise ValueError('response limit')
        doc = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=_pairs)
        if type(doc) is not dict or set(doc) != {'schema','status','steps','values'} or doc['schema'] != 'aevrix.result.v1' or doc['status'] != 'ok':
            raise ValueError('invalid result envelope')
        steps, values = doc['steps'], doc['values']
        if type(steps) is not int or not 0 <= steps <= budget or type(values) is not list or len(values) > steps:
            raise ValueError('invalid result bounds')
        out = []
        for item in values:
            if type(item) is not dict or len(item) != 2:
                raise ValueError('invalid value')
            kind = item.get('type')
            if kind == 'int' and 'int' in item:
                value = _int64(item['int'])
            elif kind == 'bool' and type(item.get('bool')) is bool:
                value = item['bool']
            elif kind == 'string' and type(item.get('string')) is str:
                value = item['string']; value.encode('utf-8', 'strict')
            elif kind == 'string' and type(item.get('string_base64')) is str:
                encoded = item['string_base64']; value = base64.b64decode(encoded, validate=True)
                if base64.b64encode(value).decode('ascii') != encoded:
                    raise ValueError('noncanonical base64')
            elif kind == 'ints' and type(item.get('ints')) is list and len(item['ints']) <= 4096:
                value = [_int64(n) for n in item['ints']]
            else:
                raise ValueError('unknown or malformed value')
            out.append(value)
        return {'steps': steps, 'values': out}
    except (ValueError, TypeError, RecursionError, UnicodeError) as e:
        raise AevrixError('invalid structured native response') from e

class Client:
    def __init__(self, executable, timeout=5):
        self.executable = str(Path(executable).resolve(strict=True))
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 60:
            raise ValueError('timeout must be between 0 and 60 seconds')
        self.timeout = timeout

    def _run(self, code, *, engine='bytecode', budget=10000, allow_emit=False, output_bytes=MAX_BYTES, list_elements=4096, timeout_ms=0, structured=False):
        if type(allow_emit) is not bool: raise ValueError('allow_emit must be boolean')
        if type(output_bytes) is not int or not 0 <= output_bytes <= MAX_BYTES or type(list_elements) is not int or not 0 <= list_elements <= 4096:
            raise ValueError('invalid output or list budget')
        if type(timeout_ms) is not int or not 0 <= timeout_ms <= 60000:
            raise ValueError('invalid cooperative timeout')
        if not isinstance(code, str):
            raise ValueError('code must be text')
        source = code.encode('utf-8', errors='strict')
        if len(source) > MAX_BYTES or type(budget) is not int or not 1 <= budget <= 10000 or engine not in ENGINES:
            raise ValueError('invalid source, engine or budget')
        if structured and engine not in ENGINES[:3]:
            raise ValueError('structured results require a direct engine')
        args = [self.executable, '-stdin', '-engine', engine, '-budget', str(budget), '-output-bytes', str(output_bytes), '-list-elements', str(list_elements)]
        if timeout_ms: args += ['-timeout-ms', str(timeout_ms)]
        if allow_emit: args.append('-allow-emit')
        if structured: args.append('-json')
        try:
            p = subprocess.run(args, input=source, capture_output=True, timeout=self.timeout, shell=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise AevrixError('native execution failed or timed out') from e
        if p.returncode or len(p.stdout) > (MAX_JSON if structured else output_bytes) or p.stderr:
            raise AevrixError(p.stderr[:1024].decode('utf-8', 'replace') or 'native execution failed')
        return _decode_report(p.stdout, budget) if structured else p.stdout

    def run(self, code, *, engine='bytecode', budget=10000, allow_emit=False, output_bytes=MAX_BYTES, list_elements=4096, timeout_ms=0):
        return self._run(code, engine=engine, budget=budget, allow_emit=allow_emit, output_bytes=output_bytes, list_elements=list_elements, timeout_ms=timeout_ms)

    def run_structured(self, code, *, engine='bytecode', budget=10000, allow_emit=False, output_bytes=MAX_BYTES, list_elements=4096, timeout_ms=0):
        """Return steps and native Python values; invalid UTF-8 strings are bytes."""
        return self._run(code, engine=engine, budget=budget, allow_emit=allow_emit, output_bytes=output_bytes, list_elements=list_elements, timeout_ms=timeout_ms, structured=True)

    def run_values(self, code, **options):
        return self.run_structured(code, **options)['values']
