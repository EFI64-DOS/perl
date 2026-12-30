#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble guest files. Never load guest Config.pm into the host Perl."""
from pathlib import Path
import os, re, shutil, subprocess as sp, sys
from extensions import extensions

src=Path(__file__).resolve().parent/'upstream'
gen,exe,include,compiler=map(Path,sys.argv[1:])
stage=gen/'stage'
lib=stage/'usr/lib/perl5'
if stage.exists(): shutil.rmtree(stage)

def copy(f,to):
    to.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(f,to)

copy(exe,stage/'usr/bin/perl.exe')
for name in ('Artistic','Copying','README'):
    copy(src/name,stage/'usr/share/doc/perl'/name)
for root in [src/'lib'] + [
        d for tree in ('cpan','dist','ext') for d in sorted((src/tree).glob('*/lib'))]:
    for f in root.rglob('*'):
        rel=f.relative_to(root)
        if f.suffix in ('.pm','.pl','.al','.ix') and 't' not in rel.parts and f.is_file():
            copy(f,lib/rel)
for name,base,pm in extensions:
    copy((src/base).parent/pm,lib/(name.replace('::','/')+'.pm'))
for pm in ('ext/B/O.pm','ext/re/re.pm','dist/if/if.pm','cpan/Memoize/Memoize.pm'):
    copy(src/pm,lib/Path(pm).name)
copy(src/'ext/PerlIO-scalar/scalar.pm',lib/'PerlIO/scalar.pm')
# mktables updates its input tree. Work on a private copy.
unicode=gen/'tables/unicore'
shutil.copytree(src/'lib/unicore',unicode,dirs_exist_ok=True)
(unicode.parent/'pod').mkdir(exist_ok=True)
sp.run(['perl','unicore/mktables','-C','unicore','-P','pod'],cwd=unicode.parent,check=True)
for f in unicode.rglob('*'):
    if f.is_file() and (f.suffix in ('.pl','.pm') or f.name=='version'):
        copy(f,lib/'unicore'/f.relative_to(unicode))
for f in (src/'ext/B/B').glob('*.pm'): copy(f,lib/'B'/f.name)
os.chdir(gen)
cfg=dict(re.findall("^([a-zA-Z_0-9]+)='(.*)'$",Path('config.sh').read_text(),re.M))
Path('lib').mkdir(exist_ok=True)
copy(src/'myconfig.SH',Path('myconfig.SH'))
# configpm ends by loading the newly created module. That validation must
# run under the matching guest executable, not under the host version.
config=(src/'configpm').read_text().replace('# Now do some simple tests','exit 0; # Now do some simple tests')
major,minor,patch=map(int,cfg['version'].split('.'))
config=config.replace('sprintf "%vd", $^V',repr(cfg['version']))
config=config.replace('$], $export_funcs',f"'{major}.{minor:03d}{patch:03d}', $export_funcs")
sp.run(['perl','-','--no-glossary'],input=config,text=True,check=True)
for f in ('Config.pm','Config_heavy.pl'): copy(Path('lib')/f,lib/f)
(lib/'Config_git.pl').write_text("$Config::Git_Data=\"git_commit_id='e122cbea1a01'\\n\"; 1;\n")
macros=sp.check_output([compiler,'--target=x86_64-unknown-windows','-U_WIN32','-U_WIN64','-nostdlibinc','-I',include,'-E','-dM','-include','errno.h','-x','c','/dev/null'],text=True)
errors=dict(re.findall(r'^#define (E[A-Z0-9_]+) (\d+|E[A-Z0-9_]+)$',macros,re.M))
pairs=[]
for key,val in errors.items():
    while val in errors: val=errors[val]
    pairs.append(f"'{key}'=>{int(val)}")
script=(src/'ext/Errno/Errno_pm.PL').read_text()
script=script[:script.index('my @files = get_files();')]+'%err=('+','.join(pairs)+');\n'+script[script.index('write_errno_pm();'):]
script=script[:script.index('# create the CPP input')]+script[script.index('# escape $Config'):]
script=script.replace("@Config{'archname', 'osvers'}",repr((cfg['archname'],cfg['osvers'])))
sp.run(['perl'],input=script,text=True,check=True)
copy(Path('Errno.pm'),lib/'Errno.pm')
for name,tree in [('DynaLoader','ext'),('XSLoader','dist')]:
    script=(src/tree/name/(name+'_pm.PL')).read_text()
    # The loader generators otherwise embed the host's extension suffix.
    # Requiring the host DynaLoader also reloads the host Config and mod2fname.
    if name=='XSLoader':
        version=re.search(r"our \$VERSION = '([0-9.]+)'",(lib/'DynaLoader.pm').read_text()).group(1)
        script=script.replace('eval { require DynaLoader };',f"$DynaLoader::VERSION='{version}';")
    fields=('dlext','so','dlsrc','osname','libpth','path_sep','ldlibpthname','d_libname_unique')
    settings=','.join(repr(key)+'=>'+repr(cfg.get(key,'')) for key in fields)
    script=script.replace('use Config;', 'our %Config=('+settings+'); %Config::Config=%Config;', 1)
    sp.run(['perl'],input=script,text=True,check=True)
    copy(Path(name+'.pm'),lib/(name+'.pm'))
