# SPDX-License-Identifier: MIT
prepare_source(perl perl/perl5 e122cbea1a01e2ff9382429b8c91b035513e46a0 perl.c)
set(src "${CMAKE_CURRENT_SOURCE_DIR}/upstream")
set(gen "${CMAKE_CURRENT_BINARY_DIR}")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS extensions.py configure.py ../gnu/gnulib/src/posix.c ../musl-libc/upstream/src/stdio/freopen.c upstream/patchlevel.h upstream/win32/config.gc)
execute_process(COMMAND python3 "${CMAKE_CURRENT_SOURCE_DIR}/configure.py" "${gen}" COMMAND_ERROR_IS_FATAL ANY)
file(GLOB sources CONFIGURE_DEPENDS "${src}/*.c")
list(REMOVE_ITEM sources "${src}/miniperlmain.c" "${src}/generate_uudmap.c" "${src}/malloc.c" "${src}/vutil.c")
add_executable(PERL.EXE ${sources} ../gnu/gnulib/src/passwd.c compat.c "${gen}/posix.c" "${gen}/reopen.c" ../gnu/gnulib/src/pipes.c)
target_compile_options(PERL.EXE PRIVATE "-ffile-prefix-map=${EFI64DOS_WORKSPACE}=/src" -Os -fwrapv -fno-strict-aliasing -U_MSC_VER)
target_compile_definitions(PERL.EXE PRIVATE _GNU_SOURCE PERL_CORE EDOS_DIR_DOT_ENTRIES NO_ENV_ARRAY_IN_MAIN)
target_include_directories(PERL.EXE PRIVATE "${gen}" "${src}" ../gnu/gnulib/src)
target_link_libraries(PERL.EXE PRIVATE EFI64DOS::runtime)
target_link_options(PERL.EXE PRIVATE --stack 4194304)
add_dependencies(PERL.EXE host-tcc)
set_source_files_properties(${sources} PROPERTIES COMPILE_DEFINITIONS "open=perl_open;mkdir=perl_mkdir;setlocale=perl_setlocale")
set_source_files_properties("${gen}/reopen.c" PROPERTIES
    INCLUDE_DIRECTORIES "${EFI64DOS_WORKSPACE}/musl-libc/internal;${CMAKE_BINARY_DIR}/musl-libc/edos/internal"
    COMPILE_OPTIONS "-include;port.h")
set(xs)
include("${gen}/extensions.cmake")
target_sources(PERL.EXE PRIVATE "${gen}/perlmain.c" ${xs} upstream/ext/File-Glob/bsd_glob.c)
set_property(SOURCE "${gen}/xs_Cwd.c" APPEND PROPERTY COMPILE_DEFINITIONS DOUBLE_SLASHES_SPECIAL=0)

add_custom_command(OUTPUT "${gen}/guest.stamp"
    COMMAND python3 "${CMAKE_CURRENT_SOURCE_DIR}/stage.py" "${gen}"
            "$<TARGET_FILE:PERL.EXE>" "${CMAKE_BINARY_DIR}/musl-libc/edos/include" "${CMAKE_C_COMPILER}"
    COMMAND "${CMAKE_COMMAND}" -E touch "${gen}/guest.stamp"
    DEPENDS PERL.EXE stage.py extensions.py "${gen}/config.sh"
    VERBATIM)
add_custom_target(perl-guest ALL DEPENDS "${gen}/guest.stamp")
install(DIRECTORY "${gen}/stage/" DESTINATION . COMPONENT perl EXCLUDE_FROM_ALL)
