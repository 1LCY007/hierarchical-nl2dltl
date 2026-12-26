"""Strict concrete-syntax checks; never a semantic correctness proof."""
import re


class FormulaError(ValueError):
    pass


class Parser:
    def __init__(self, text, atoms, locals_):
        if not isinstance(text, str):
            raise FormulaError('formula must be a string')
        self.tokens = []
        pos = 0
        pattern = re.compile(r'\s*([A-Za-z_][A-Za-z_0-9]*|[0-9]+|[()<>,])')
        while pos < len(text.rstrip()):
            match = pattern.match(text, pos)
            if not match:
                raise FormulaError(f'invalid token at character {pos}')
            self.tokens.append(match[1])
            pos = match.end()
        self.i, self.atoms, self.locals = 0, atoms, locals_

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected=None):
        token = self.peek()
        if token is None or (expected is not None and token != expected):
            raise FormulaError(f'token {self.i}: expected {expected or "operand"}, got {token!r}')
        self.i += 1
        return token

    def expr(self, level):
        left = self.unary(level)
        operators = {'state': {'AND', 'OR'}, 'local': {'AND', 'U'},
                     'block': {'AND', 'U', 'CHOP'}, 'global': {'AND', 'CHOP'}}[level]
        while self.peek() in operators:
            operator = self.take()
            left = {"op": operator, "args": [left, self.unary(level)]}
        return left

    def unary(self, level):
        token = self.peek()
        if token == 'not' and level != 'global':
            self.take()
            return {"op": "not", "args": [self.unary(level)]}
        elif token == '(':
            self.take()
            tree = self.expr(level)
            self.take(')')
            return tree
        elif token == 'True' and level != 'global':
            self.take()
            return {'op': 'True'}
        elif token == '<' and level in ('local', 'block'):
            self.take()
            state = self.expr('state')
            self.take(',')
            duration = self.take()
            if not duration.isdigit() or int(duration) <= 0:
                raise FormulaError('duration must be a positive integer execution-step count')
            self.take('>')
            return {'op': 'hold', 'state': state, 'duration': int(duration)}
        else:
            name = self.take()
            allowed = self.atoms if level == 'state' else self.locals if level == 'global' else {}
            if name not in allowed:
                raise FormulaError(f'unknown {level} reference or unsupported operator: {name}')

            return {'op': 'ref', 'name': name}

    def parse(self, level):
        tree = self.expr(level)
        if self.peek() is not None:
            raise FormulaError(f'token {self.i}: unexpected {self.peek()!r} in {level} formula')
        if level == 'block':
            # Inline notation for a composition tree over ordinary local fragments.
            pending = [(tree, True)]
            while pending:
                node, composition = pending.pop()
                if node['op'] == 'CHOP' and not composition:
                    raise FormulaError('CHOP cannot occur inside a local Until or negation')
                outer = composition and node['op'] in ('AND', 'CHOP')
                pending.extend((arg, outer) for arg in node.get('args', []))
        return tree


RESERVED = {'True', 'not', 'AND', 'OR', 'U', 'CHOP', 'F', 'G', 'X'}


def validate(output):
    errors = []
    if not isinstance(output, dict):
        return {'valid': False, 'errors': ['output must be an object'], 'semantic_verified': False}
    fields = {'atomic_propositions': dict, 'duration_assumptions': dict,
              'local_fragments': dict, 'global_formula': str,
              'complete_specification': dict, 'explanation': list, 'uncertainties': list}
    for key, kind in fields.items():
        if not isinstance(output.get(key), kind):
            errors.append(f'{key}: required {kind.__name__}')
    if errors:
        return {'valid': False, 'errors': errors, 'semantic_verified': False}
    atoms, locals_ = output['atomic_propositions'], output['local_fragments']
    for key, mapping in [('atomic_propositions', atoms), ('local_fragments', locals_)]:
        if not mapping:
            errors.append(f'{key}: must not be empty')
        for name, value in mapping.items():
            if (not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name)
                    or name in RESERVED or re.fullmatch(r'edge_?[0-9]+', name, re.I)):
                errors.append(f'{key}.{name}: invalid or reserved identifier')
            if not isinstance(value, str) or not value.strip():
                errors.append(f'{key}.{name}: required nonempty string')
    if set(atoms) & set(locals_):
        errors.append('atomic and local identifiers must be disjoint')
    for key in ('explanation', 'uncertainties'):
        if any(not isinstance(item, str) for item in output[key]):
            errors.append(f'{key}: items must be strings')
    for name, formula in locals_.items():
        try:
            Parser(formula, atoms, locals_).parse('block')
        except (FormulaError, RecursionError) as exc:
            errors.append(f'local_fragments.{name}: {exc}')
    try:
        Parser(output['global_formula'], atoms, locals_).parse('global')
    except (FormulaError, RecursionError) as exc:
        errors.append(f'global_formula: {exc}')
    expected = {'phi': output['global_formula'], 'Psi': locals_}
    if output['complete_specification'] != expected:
        errors.append('complete_specification: expected {phi: global_formula, Psi: local_fragments}')
    return {'valid': not errors, 'errors': errors, 'semantic_verified': False}
