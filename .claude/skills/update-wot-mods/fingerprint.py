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


def mod_sources(folder):
    for base, _, files in os.walk(folder):
        for name in files:
            if name.endswith('.py'):
                with open(os.path.join(base, name)) as source:
                    yield ast.parse(source.read())


def uses(folder, game):
    modules, words, missing = {}, set(), set()
    for tree in mod_sources(folder):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if game.path(alias.name):
                        modules.setdefault(alias.name, set())
            elif isinstance(node, ast.ImportFrom) and node.module and not node.module.startswith('gui.mods'):
                if game.path(node.module):
                    modules.setdefault(node.module, set())
                    for alias in node.names:
                        if game.path(node.module + '.' + alias.name):
                            modules.setdefault(node.module + '.' + alias.name, set())
                        else:
                            modules[node.module].add(alias.name)
                elif node.module.split('.')[0] in ('gui', 'gun', 'helpers', 'skeletons', 'messenger', 'items',
                                                   'constants', 'AvatarInputHandler', 'frameworks', 'aih_constants',
                                                   'chat_shared', 'debug_utils'):
                    missing.add(node.module)
            elif isinstance(node, ast.Str):
                if '.' in node.s and ' ' not in node.s and game.path(node.s):
                    modules.setdefault(node.s, set())
                words.add(node.s)
            elif isinstance(node, ast.Attribute):
                words.add(node.attr)
            elif isinstance(node, ast.Name):
                words.add(node.id)
    return modules, words, missing


def plain(word):
    """The method name inside a mangled private name such as _Class__method."""
    return '__' + word.split('__', 1)[1] if word.startswith('_') and '__' in word[1:] else word


def main(package, folder):
    game = Game(package)
    modules, words, missing = uses(folder, game)
    words |= set(plain(word) for word in words)
    result = {}
    for module, imported in modules.items():
        code = game.code(module)
        gone = sorted(name for name in imported if name != '*' and name not in code.co_names)
        missing.update('%s.%s' % (module, name) for name in gone)
        used = dict((name, digest(flat(part))) for name, part in definitions(code) if name.split('.')[-1] in words)
        result[module] = {'all': digest(flat(code)), 'used': used}
    json.dump({'modules': result, 'missing': sorted(missing)}, sys.stdout)


def listing(package, module):
    code = Game(package).code(module)
    for name, part in [(module, code)] + list(definitions(code)):
        print '\n== %s(%s)' % (name, ', '.join(part.co_varnames[:part.co_argcount]))
        instructions(part)


def instructions(code):
    raw, at, extended = code.co_code, 0, 0
    while at < len(raw):
        op = ord(raw[at])
        at += 1
        text = dis.opname[op]
        if op >= dis.HAVE_ARGUMENT:
            arg = ord(raw[at]) + ord(raw[at + 1]) * 256 + extended
            at += 2
            extended = arg * 65536 if op == dis.EXTENDED_ARG else 0
            if op in dis.hasconst:
                const = code.co_consts[arg]
                text += ' ' + ('<code %s>' % const.co_name if isinstance(const, types.CodeType) else repr(const))
            elif op in dis.hasname:
                text += ' ' + code.co_names[arg]
            elif op in dis.haslocal:
                text += ' ' + code.co_varnames[arg]
            elif op in dis.hascompare:
                text += ' ' + dis.cmp_op[arg]
            elif op in dis.hasfree:
                text += ' ' + (code.co_cellvars + code.co_freevars)[arg]
            elif op not in dis.hasjrel and op not in dis.hasjabs:
                text += ' %d' % arg
        print '  ' + text


if sys.argv[2] == '--listing':
    listing(sys.argv[1], sys.argv[3])
else:
    main(*sys.argv[1:])
