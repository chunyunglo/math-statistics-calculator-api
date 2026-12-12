import ast
import math
import operator
import statistics

MAX_EXPRESSIONS = 1000
MAX_EXPR_CHARS = 1000
MAX_NUMBERS = 100000
MAX_LIST_LITERAL = 10000
MAX_POWER = 10000
BIG = 10 ** 300
ALL_STATS = ['count', 'sum', 'mean', 'median', 'mode', 'min', 'max', 'range',
             'variance', 'stdev', 'pvariance', 'pstdev']


def _fact(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > 1000:
        raise ValueError('factorial needs an integer between 0 and 1000')
    return math.factorial(n)


FUNCTIONS = {
    'sqrt': math.sqrt, 'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
    'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
    'log': math.log, 'log10': math.log10, 'log2': math.log2, 'exp': math.exp,
    'floor': math.floor, 'ceil': math.ceil, 'abs': abs, 'round': round,
    'min': min, 'max': max, 'sum': sum, 'factorial': _fact, 'gcd': math.gcd,
    'radians': math.radians, 'degrees': math.degrees,
    'mean': statistics.mean, 'median': statistics.median,
    'stdev': statistics.stdev, 'variance': statistics.variance,
}
NAMES = {'pi': math.pi, 'e': math.e, 'tau': math.tau}
BINARY = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _pow(a, b):
    if abs(a) > MAX_POWER and isinstance(a, int) or abs(b) > MAX_POWER and isinstance(b, int):
        raise ValueError('exponent or base is too large')
    return operator.pow(a, b)


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant):
        if not _is_number(node.value):
            raise ValueError('only numbers are allowed')
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        if len(node.elts) > MAX_LIST_LITERAL:
            raise ValueError('list is too long')
        return [_eval(el) for el in node.elts]
    if isinstance(node, ast.Name):
        if node.id in NAMES:
            return NAMES[node.id]
        raise ValueError(f'unknown name "{node.id}"')
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
        v = _eval(node.operand)
        if not _is_number(v):
            raise ValueError('operators only work on numbers')
        return UNARY[type(node.op)](v)
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        a = _eval(node.left)
        b = _eval(node.right)
        if not _is_number(a) or not _is_number(b):
            raise ValueError('operators only work on numbers')
        if isinstance(node.op, ast.Pow):
            return _pow(a, b)
        return BINARY[type(node.op)](a, b)
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS or node.keywords:
            name = node.func.id if isinstance(node.func, ast.Name) else 'call'
            raise ValueError(f'function "{name}" is not available')
        args = [_eval(a) for a in node.args]
        return FUNCTIONS[node.func.id](*args)
    raise ValueError('unsupported syntax')


def _num(x, decimals):
    if x is None:
        return None
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError('result is not a number')
    if isinstance(x, int):
        if abs(x) > BIG:
            raise ValueError('result is too large')
        return x
    if not math.isfinite(x):
        raise ValueError('result is not a finite number')
    x = round(x, decimals)
    if x.is_integer() and abs(x) < 1e15:
        return int(x)
    return x


def _evaluate(expressions, decimals):
    rows = []
    for expr in expressions:
        try:
            tree = ast.parse(expr.strip(), mode='eval')
            result = _num(_eval(tree), decimals)
        except Exception as exc:  # noqa: BLE001 - report any evaluation problem as bad input
            raise ValueError(f'Cannot evaluate "{expr}": {exc}') from None
        rows.append({'type': 'expression', 'expression': expr, 'result': result})
    return rows


def _stats(numbers, wanted, d):
    n = len(numbers)
    all_int = all(isinstance(v, int) for v in numbers)
    calc = {
        'count': lambda: n,
        'sum': lambda: sum(numbers) if all_int else math.fsum(numbers),
        'mean': lambda: statistics.mean(numbers),
        'median': lambda: statistics.median(numbers),
        'mode': lambda: [_num(m, d) for m in statistics.multimode(numbers)],
        'min': lambda: min(numbers),
        'max': lambda: max(numbers),
        'range': lambda: max(numbers) - min(numbers),
        'variance': lambda: statistics.variance(numbers) if n > 1 else None,
        'stdev': lambda: statistics.stdev(numbers) if n > 1 else None,
        'pvariance': lambda: statistics.pvariance(numbers),
        'pstdev': lambda: statistics.pstdev(numbers),
    }
    row = {'type': 'statistics'}
    try:
        for name in wanted:
            value = calc[name]()
            row[name] = value if name == 'mode' else _num(value, d)
    except (OverflowError, ValueError, ZeroDivisionError, statistics.StatisticsError) as exc:
        raise ValueError(f'Cannot compute statistics: {exc}') from None
    return row


def run(data: dict) -> list[dict]:
    if not isinstance(data, dict):
        raise ValueError('input must be an object')

    decimals = data.get('decimals')
    if decimals is None:
        decimals = 10
    if isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= 15:
        raise ValueError('"decimals" must be an integer between 0 and 15')

    expressions = data.get('expressions')
    if isinstance(expressions, str):
        expressions = [expressions]
    if expressions is None:
        expressions = []
    if not isinstance(expressions, list):
        raise ValueError('"expressions" must be a list of strings')
    if len(expressions) > MAX_EXPRESSIONS:
        raise ValueError(f'"expressions" has more than {MAX_EXPRESSIONS} items')
    for expr in expressions:
        if not isinstance(expr, str) or not expr.strip():
            raise ValueError('every expression must be a non-empty string')
        if len(expr) > MAX_EXPR_CHARS:
            raise ValueError(f'an expression is longer than {MAX_EXPR_CHARS} characters')
        if '^' in expr:
            raise ValueError('use ** for powers; "^" is not supported')

    numbers = data.get('numbers')
    if numbers is None:
        numbers = []
    if not isinstance(numbers, list):
        raise ValueError('"numbers" must be a list of numbers')
    if len(numbers) > MAX_NUMBERS:
        raise ValueError(f'"numbers" has more than {MAX_NUMBERS} values')
    for v in numbers:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError('every value in "numbers" must be a number')
        if isinstance(v, float) and not math.isfinite(v):
            raise ValueError('"numbers" must not contain NaN or infinity')
        if abs(v) > BIG:
            raise ValueError('a value in "numbers" is too large')

    wanted = data.get('statistics')
    if wanted is None or wanted == []:
        wanted = list(ALL_STATS)
    if not isinstance(wanted, list):
        raise ValueError('"statistics" must be a list of statistic names')
    for w in wanted:
        if not isinstance(w, str) or w not in ALL_STATS:
            raise ValueError('"statistics" may only contain: ' + ', '.join(ALL_STATS))
    wanted = list(dict.fromkeys(wanted))

    if not expressions and not numbers:
        raise ValueError('provide at least one expression in "expressions" or a non-empty list in "numbers"')

    rows = []
    if expressions:
        rows.extend(_evaluate(expressions, decimals))
    if numbers:
        rows.append(_stats(numbers, wanted, decimals))
    return rows
