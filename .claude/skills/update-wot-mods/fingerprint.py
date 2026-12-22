"""Python 2.7: prints, as JSON, the game code one mod uses with a hash of each part, or lists one game module."""
import ast
import dis
import hashlib
import json
import marshal
import os
import sys
import types
import zipfile

ROOTS = ('scripts/client/', 'scripts/common/', 'scripts/client_common/')


def digest(value):
    return hashlib.sha1(value).hexdigest()[:10]


def flat(code):
    consts = [flat(const) if isinstance(const, types.CodeType) else repr(const) for const in code.co_consts]
    return repr((code.co_name, code.co_code, code.co_names, code.co_varnames, code.co_flags, consts))


def definitions(code, prefix=''):
    for const in code.co_consts:
        if isinstance(const, types.CodeType) and not const.co_name.startswith('<'):
            name = prefix + const.co_name
            yield name, const
            for inner in definitions(const, name + '.'):
                yield inner


class Game(object):

    def __init__(self, package):
        self._zip = zipfile.ZipFile(package)
        self._names = set(self._zip.namelist())

    def path(self, module):
        for root in ROOTS:
            for tail in ('.pyc', '/__init__.pyc'):
                path = root + module.replace('.', '/') + tail
                if path in self._names:
                    return path

    def code(self, module):
        return marshal.loads(self._zip.read(self.path(module))[8:])


def operations(code):
    raw, at, extended = code.co_code, 0, 0
    while at < len(raw):
        op, arg = ord(raw[at]), None
        at += 1
        if op >= dis.HAVE_ARGUMENT:
            arg = ord(raw[at]) + ord(raw[at + 1]) * 256 + extended
            at += 2
            extended = arg * 65536 if op == dis.EXTENDED_ARG else 0
        yield dis.opname[op], arg


def imports(code):
    """What a game module itself imports: its name for the thing -> (module, the thing's own name)."""
    found, stars, source, original = {}, [], None, None
    for name, arg in operations(code):
        if name == 'IMPORT_NAME':
            source, original = code.co_names[arg], None
        elif name == 'IMPORT_STAR':
            stars.append(source)
        elif name == 'IMPORT_FROM':
            original = code.co_names[arg]
        elif name in ('STORE_NAME', 'STORE_GLOBAL') and original:
            found[code.co_names[arg]] = (source, original)
            original = None
    return found, stars


def bases(code):
    """Class name -> the names of its base classes, for the classes one module defines."""
    found, pending, loaded = {}, None, []
    for name, arg in operations(code):
        const = code.co_consts[arg] if name == 'LOAD_CONST' else None
        if isinstance(const, str):
            pending, loaded = const, []
        elif name in ('LOAD_NAME', 'LOAD_GLOBAL'):
            loaded.append(code.co_names[arg])
        elif isinstance(const, types.CodeType) and const.co_name == pending:
            found[pending] = loaded
    return found


def names_in(code):
    names = set(code.co_names)
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            names |= names_in(const)
        elif isinstance(const, str):
            names.add(const)
    return names


def mod_sources(folder):
    for base, _, files in os.walk(folder):
        for name in files:
            if name.endswith('.py'):
                with open(os.path.join(base, name)) as source:
                    yield ast.parse(source.read())


def plain(word):
    """The method name inside a mangled private name such as _Class__method."""
    return '__' + word.split('__', 1)[1] if word.startswith('_') and '__' in word[1:] else word


def uses(folder):
    """The modules a mod imports or names, with what it takes from each, and every word in its code."""
    modules, words = {}, set()
    for tree in mod_sources(folder):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.setdefault(alias.name, set())
            elif isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    modules.setdefault(node.module, set()).add(alias.name)
                    modules.setdefault(node.module + '.' + alias.name, set())
                    words.add(alias.name)
            elif isinstance(node, ast.Str):
                if '.' in node.s and ' ' not in node.s:
                    modules.setdefault(node.s, set())
                words.add(node.s)
            elif isinstance(node, ast.Attribute):
                words.add(node.attr)
            elif isinstance(node, ast.Name):
                words.add(node.id)
    return modules, words | set(plain(word) for word in words)


class Reader(object):

    def __init__(self, game, words):
        self._game = game
        self._words = words
        self.taken = {}
        self.missing = set()

    def read(self, module, name=None):
        """Notes a module, and follows one name to where it is defined and to its base classes."""
        if (module, name) in self.taken.setdefault(module, set()):
            return True
        self.taken[module].add((module, name))
        code = self._game.code(module)
        if name is None or self._game.path(module + '.' + name):
            for defined, _ in definitions(code):
                if defined in self._words and defined in bases(code):
                    self.read(module, defined)
            return True
        found, stars = imports(code)
        if name in bases(code):
            for base in bases(code)[name]:
                self.read(module, base)
            return True
        if name in found:
            return self._follow(module, *found[name])
        if name in code.co_names:
            return True
        return any(self._follow(module, star, name) for star in stars)

    def _follow(self, module, source, name):
        for candidate in (source, module + '.' + source, module.rpartition('.')[0] + '.' + source):
            if self._game.path(candidate):
                if self._game.path(candidate + '.' + name):
                    return self.read(candidate + '.' + name)
                return self.read(candidate, name)
        return True

    def result(self, module):
        code = self._game.code(module)
        parts = dict(definitions(code))
        used = dict((name, digest(flat(part))) for name, part in parts.items() if name.split('.')[-1] in self._words)
        values = set(code.co_names[arg] for name, arg in operations(code) if name == 'STORE_NAME')
        plain_values = (values - set(parts) - set(imports(code)[0])) & self._words
        if plain_values:
            used['<module level>'] = digest(repr((code.co_code, code.co_names,
                                                  [repr(const) for const in code.co_consts
                                                   if not isinstance(const, types.CodeType)])))
        return {'all': digest(flat(code)), 'used': used, 'names': sorted(names_in(code) & self._words)}


def main(package, folder):
    game = Game(package)
    wanted, words = uses(folder)
    reader = Reader(game, words)
    missing = set()
    for module, names in wanted.items():
        if game.path(module):
            reader.read(module)
            missing.update('%s.%s' % (module, name) for name in names if name != '*' and not reader.read(module, name))
    json.dump({'modules': dict((module, reader.result(module)) for module in reader.taken), 'missing': sorted(missing),
               'wanted': sorted(wanted), 'words': sorted(words)}, sys.stdout)


def listing(package, module):
    code = Game(package).code(module)
    for name, part in [(module, code)] + list(definitions(code)):
        print '\n== %s(%s)' % (name, ', '.join(part.co_varnames[:part.co_argcount]))
        instructions(part)


def instructions(code):
    for name, arg in operations(code):
        op = dis.opmap[name]
        if op in dis.hasconst:
            const = code.co_consts[arg]
            name += ' ' + ('<code %s>' % const.co_name if isinstance(const, types.CodeType) else repr(const))
        elif op in dis.hasname:
            name += ' ' + code.co_names[arg]
        elif op in dis.haslocal:
            name += ' ' + code.co_varnames[arg]
        elif op in dis.hascompare:
            name += ' ' + dis.cmp_op[arg]
        elif op in dis.hasfree:
            name += ' ' + (code.co_cellvars + code.co_freevars)[arg]
        elif arg is not None and op not in dis.hasjrel and op not in dis.hasjabs:
            name += ' %d' % arg
        print '  ' + name


if __name__ == '__main__':
    if sys.argv[2] == '--listing':
        listing(sys.argv[1], sys.argv[3])
    else:
        main(*sys.argv[1:])
