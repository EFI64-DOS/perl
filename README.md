# Perl for EFI64-DOS

This port builds the upstream Perl 5.45.7 development interpreter as a native
x86-64 EDOS executable using the EFI64-DOS musl runtime. It uses the local
`perl/upstream` checkout or fetches the pinned Perl revision if absent. The
cross-build writes generated files to the build tree.

## Build a developer disk

Use the normal EFI64-DOS build prerequisites, a host C compiler, Python 3.9+
and a recent host Perl (tested with 5.44) with ExtUtils::MakeMaker,
ExtUtils::Constant, ExtUtils::ParseXS and Devel::PPPort. Ensure this Perl is
first on PATH. Run from the directory containing system, legacy and perl.

```sh
cmake -S system -B cmake-build-debug -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/system/x86_64-efi-toolchain.cmake" \
  -DCMAKE_BUILD_TYPE=Debug -DBUILD_PERL=ON
cmake --build cmake-build-debug --target perl-bootdisk -j4
qemu-system-x86_64 -m 2048 -smp 4 -snapshot \
  -drive file=cmake-build-debug/efi64dos-perl.img,format=raw,if=ide
```

The optional disk contains the complete staged tree. The standard installer
and its manifest are unchanged. To export the files without building a disk,
use the following commands with the same configuration.

```sh
cmake --build cmake-build-debug --target perl-guest -j4
cmake --install cmake-build-debug --component perl --prefix "$PWD/perl/build/root"
```

Copy the resulting `usr` tree to the guest, preserving directories. The
executable is `/usr/bin/perl.exe`. Its modules, target Config and Unicode
tables live in `/usr/lib/perl5`. Site modules can use `/usr/local/lib/perl5`
or `PERL5LIB`. For scripts use `#!/usr/bin/perl.exe` or invoke Perl directly.

```sh
perl -v
perl -V
perl -MFile::Temp=tempfile -e 'my ($fh,$path)=tempfile(); print "$path\n"'
```

## Scope and verification

Perl uses static XS registration. Run `perl -V:static_ext` to list the 15
built-in extensions. Third-party binary XS loading and the entire set of
optional CPAN extensions are outside this port. POSIX reports unsupported
operations for mkfifo, pause, sigpending, sigsuspend and tzset. The port uses
the OS single C.UTF-8 locale.

For verification, a disposable QEMU disk also carried GNU Autoconf 2.72
scripts and their Autom4te modules. Perl syntax checks passed for autom4te,
autoheader, autoreconf, autoscan, autoupdate and ifnames. Running ifnames on
C input and autoreconf --version worked. The optional `autotools-bootdisk` adds native GNU M4, Autoconf and Automake.
See `gnu/AUTOTOOLS.md` in the workspace.

The Perl distribution includes its Artistic and GNU GPL terms. The staging
tree includes the upstream README, Artistic and Copying in
`/usr/share/doc/perl`. Individual bundled modules retain their own notices.
