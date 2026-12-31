cmake_minimum_required(VERSION 3.22)
project(eva2_windows C CXX RC)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

# The Windows app: the browser version's translated game and host code, the parts the Android and Mac apps have in place of
# the browser's, and Windows' own around them. All but this folder and app/ stay in their places and are only read.
set(PORT "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_psp/psp-web-recomp" CACHE PATH "The browser version's port")
set(PHONE "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_android" CACHE PATH "The Android app")
set(MAC "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_mac" CACHE PATH "The Mac app")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
# x86-64-v2 (SSE4.2): Windows 11 runs on no processor without it, Windows 10 on a few old ones. app/main.cpp looks for it before
# anything else of the program runs, and the installer before it installs. wchar_t and the rest of Windows' calls in Unicode.
add_compile_options(-march=x86-64-v2 -mtune=generic -fno-strict-aliasing)
add_compile_definitions(UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN _WIN32_WINNT=0x0A00 WINVER=0x0A00 _USE_MATH_DEFINES)

set(CORE "${PORT}/PSPRecomp")
set(GAME "${PORT}/profile/generated/eva2psp")
set(HOST "${CMAKE_BINARY_DIR}/host")
execute_process(COMMAND "${Python3_EXECUTABLE}" "${PHONE}/tools/carry_over.py" "${PORT}/profile/host" "${HOST}" RESULT_VARIABLE failed)
if(failed)
    message(FATAL_ERROR "carry_over.py stopped")
endif()
file(GLOB PORT_HOST CONFIGURE_DEPENDS "${PORT}/profile/host/*.cpp" "${PORT}/profile/host/*.hpp")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${PORT_HOST} "${PHONE}/tools/carry_over.py")

add_library(core STATIC
    "${CORE}/src/decoder.cpp" "${CORE}/src/deflate.cpp" "${CORE}/src/elf32.cpp" "${CORE}/src/guest_memory.cpp" "${CORE}/src/interpreter.cpp"
    "${CORE}/src/nid_registry.cpp" "${CORE}/src/program_analysis.cpp" "${CORE}/src/runtime.cpp" "${CORE}/src/sha256.cpp")
target_include_directories(core PUBLIC "${CORE}/include")
target_compile_options(core PUBLIC "SHELL:-include algorithm" "SHELL:-include cstdlib" PRIVATE -O3 -w)
target_compile_definitions(core PUBLIC PSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH)

file(GLOB_RECURSE TRANSLATED CONFIGURE_DEPENDS "${GAME}/*.cpp")
add_library(game STATIC ${TRANSLATED})
target_link_libraries(game PUBLIC core)
target_compile_options(game PRIVATE -O2 -w)

set(AT3 "${PORT}/profile/third_party/at3_standalone")
add_library(at3 STATIC "${AT3}/atrac.cpp" "${AT3}/atrac3.cpp" "${AT3}/atrac3plus.cpp" "${AT3}/atrac3plusdec.cpp" "${AT3}/atrac3plusdsp.cpp"
    "${AT3}/get_bits.cpp" "${AT3}/compat.cpp" "${AT3}/fft.cpp" "${AT3}/mem.cpp")
target_include_directories(at3 PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/shim" "${PORT}/profile/third_party/at3_shim" PUBLIC "${AT3}")
target_compile_options(at3 PRIVATE -O3 -w)

set(HOST_SOURCES kernel devices io modules pgd mpeg sas atrac font savedata ge ge_gl hd_textures hd_font hd_unpack ge_worker)
if(NOT EXISTS "${GAME}/modules_table.cpp")
    list(APPEND HOST_SOURCES no_modules)
endif()
if(NOT EXISTS "${GAME}/dynamic_code.cpp")
    list(APPEND HOST_SOURCES no_dynamic_code)
endif()
list(TRANSFORM HOST_SOURCES PREPEND "${HOST}/")
list(TRANSFORM HOST_SOURCES APPEND ".cpp")
add_library(host STATIC ${HOST_SOURCES} "${PHONE}/native/disc_files.cpp" platform_files.cpp save_files.cpp thread.cpp)
# This folder first: its thread.hpp stands in for the phone's, and shim/ for what the port expects of a browser or a phone.
target_include_directories(host BEFORE PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/shim" "${HOST}" "${PHONE}/native")
set_source_files_properties("${HOST}/savedata.cpp" PROPERTIES COMPILE_OPTIONS "-include;host_windows.h")
target_link_libraries(host PUBLIC core at3)
target_compile_definitions(host PUBLIC _POSIX_THREAD_SAFE_FUNCTIONS)
target_compile_options(host PRIVATE -O3 -Wall -Wextra)

# The Mac app's desk.cpp (mouse and keys) builds on the inside of the phone's controls.
file(READ "${PHONE}/native/controls.hpp" CONTROLS)
string(REGEX MATCHALL "\nprivate:\n" INSIDE "${CONTROLS}")
list(LENGTH INSIDE INSIDES)
if(NOT INSIDES EQUAL 1)
    message(FATAL_ERROR "controls.hpp has changed: ${INSIDES} private parts")
endif()
string(REPLACE "\nprivate:\n" "\nprotected:\n" CONTROLS "${CONTROLS}")
file(GENERATE OUTPUT "${CMAKE_BINARY_DIR}/phone/controls.hpp" CONTENT "${CONTROLS}")
configure_file("${PHONE}/native/controls.cpp" "${CMAKE_BINARY_DIR}/phone/controls.cpp" COPYONLY)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PHONE}/native/controls.hpp")
add_library(controls STATIC "${CMAKE_BINARY_DIR}/phone/controls.cpp" "${MAC}/native/desk.cpp" "${PHONE}/native/story.cpp")
target_include_directories(controls BEFORE PUBLIC "${CMAKE_BINARY_DIR}/phone" "${CMAKE_CURRENT_SOURCE_DIR}" "${PHONE}/native" "${MAC}/native")
target_compile_options(controls PRIVATE -O3 -Wall -Wextra)

add_library(eva2 STATIC engine.cpp layers.cpp wgl.cpp audio.cpp)
target_compile_options(eva2 PRIVATE -O3 -Wall -Wextra -Wno-cast-function-type)
target_link_libraries(eva2 PUBLIC controls host game core at3 opengl32 gdi32 dxgi ole32 uuid avrt winmm)

# ---- The app ----

set(APP "${CMAKE_CURRENT_SOURCE_DIR}/../app")
set(TESTS "${CMAKE_CURRENT_SOURCE_DIR}/../tests")
file(GLOB APP_SOURCES CONFIGURE_DEPENDS "${APP}/*.cpp")
add_custom_command(OUTPUT "${CMAKE_BINARY_DIR}/words/words.inc"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/words"
    COMMAND "${Python3_EXECUTABLE}" "${APP}/../tools/make_words.py" "${CMAKE_BINARY_DIR}/words/words.inc"
    DEPENDS ${APP_SOURCES} engine.cpp "${APP}/ja.strings" "${APP}/es.strings" "${APP}/ru.strings" "${MAC}/app/ja.lproj/Localizable.strings" "${MAC}/app/es.lproj/Localizable.strings" "${APP}/../tools/make_words.py")
# The compiler of resources does not say which files it read: without this a new version number stayed out of the program.
set_source_files_properties("${APP}/app.rc" PROPERTIES OBJECT_DEPENDS "${APP}/version.h;${APP}/app.manifest;${APP}/AppIcon.ico")
# "test" can be played by a script (tests/script.cpp) and writes to the console it was started from.
foreach(kind app test)
    add_executable(${kind} "${APP}/app.rc" ${APP_SOURCES} "${CMAKE_BINARY_DIR}/words/words.inc")
    target_include_directories(${kind} PRIVATE "${APP}" "${CMAKE_BINARY_DIR}/words" "${TESTS}")
    target_compile_options(${kind} PRIVATE $<$<COMPILE_LANGUAGE:CXX>:-O2 -Wall -Wextra -Wno-cast-function-type -Wno-missing-field-initializers>)
    # Everything it needs beyond Windows is in the program itself.
    target_link_libraries(${kind} PRIVATE eva2 -static gdiplus shlwapi comdlg32 shell32 dwmapi imm32 winhttp normaliz winmm uuid ole32 user32 gdi32)
    target_link_options(${kind} PRIVATE -municode -Wl,--gc-sections)
endforeach()
target_link_options(app PRIVATE -mwindows)
set_target_properties(app PROPERTIES OUTPUT_NAME "Evangelion 2")
target_sources(test PRIVATE "${TESTS}/script.cpp" "${TESTS}/peek.cpp")
target_compile_definitions(test PRIVATE EVA2_TESTS)
if(CMAKE_STRIP)
    add_custom_command(TARGET app POST_BUILD COMMAND "${CMAKE_STRIP}" "$<TARGET_FILE:app>" VERBATIM)
endif()
