cmake_minimum_required(VERSION 3.22)
project(eva2 C CXX)

# The engine of the app: the browser version's translated game and host code, with the phone's own parts around it.
# That code stays in its place and is only read (tools/carry_over.py).
set(PORT "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_psp/psp-web-recomp" CACHE PATH "The browser version's port")
set(EVA2_GAME_OPT "2" CACHE STRING "Optimization of the translated game")
option(EVA2_GAME_LTO "Link-time optimization across the translated game" OFF)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
# Only what Kotlin calls is to be seen from outside: calls inside the library are then plain jumps.
add_compile_options(-fvisibility=hidden -fvisibility-inlines-hidden -ffunction-sections -fdata-sections -fno-plt -fno-semantic-interposition)
# -march: every 64-bit phone since 2016 or so has these; checked when the app starts.
set(EVA2_ARCH "-march=armv8-a" CACHE STRING "Processor")
add_compile_options(${EVA2_ARCH})

set(CORE "${PORT}/PSPRecomp")
set(GAME "${PORT}/profile/generated/eva2psp")
set(HOST "${CMAKE_BINARY_DIR}/host")
execute_process(COMMAND python3 "${CMAKE_CURRENT_SOURCE_DIR}/../tools/carry_over.py" "${PORT}/profile/host" "${HOST}"
    RESULT_VARIABLE failed)
if(failed)
    message(FATAL_ERROR "tools/carry_over.py stopped")
endif()
file(GLOB PORT_HOST CONFIGURE_DEPENDS "${PORT}/profile/host/*.cpp" "${PORT}/profile/host/*.hpp")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${PORT_HOST} "${CMAKE_CURRENT_SOURCE_DIR}/../tools/carry_over.py")

add_library(core STATIC
    "${CORE}/src/decoder.cpp" "${CORE}/src/deflate.cpp" "${CORE}/src/elf32.cpp" "${CORE}/src/guest_memory.cpp" "${CORE}/src/interpreter.cpp"
    "${CORE}/src/nid_registry.cpp" "${CORE}/src/program_analysis.cpp" "${CORE}/src/runtime.cpp" "${CORE}/src/sha256.cpp")
target_include_directories(core PUBLIC "${CORE}/include")
target_compile_options(core PUBLIC "SHELL:-include algorithm" "SHELL:-include cstdlib" PRIVATE -O3 -w)
# Nothing on the phone watches single writes.
target_compile_definitions(core PUBLIC PSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH)
option(EVA2_FAST_PATHS "The recompiler's production fast paths" OFF)
if(EVA2_FAST_PATHS)
    target_compile_definitions(core PUBLIC PSPRECOMP_AOT_PRODUCTION_FASTPATHS)
endif()

file(GLOB_RECURSE TRANSLATED CONFIGURE_DEPENDS "${GAME}/*.cpp")
add_library(game STATIC ${TRANSLATED})
target_link_libraries(game PUBLIC core)
target_compile_options(game PRIVATE -O${EVA2_GAME_OPT} -w)
if(EVA2_GAME_LTO)
    target_compile_options(game PRIVATE -flto=thin)
    target_compile_options(core PRIVATE -flto=thin)
endif()

set(AT3 "${PORT}/profile/third_party/at3_standalone")
add_library(at3 STATIC "${AT3}/atrac.cpp" "${AT3}/atrac3.cpp" "${AT3}/atrac3plus.cpp" "${AT3}/atrac3plusdec.cpp" "${AT3}/atrac3plusdsp.cpp"
    "${AT3}/get_bits.cpp" "${AT3}/compat.cpp" "${AT3}/fft.cpp" "${AT3}/mem.cpp")
target_include_directories(at3 PRIVATE "${PORT}/profile/third_party/at3_shim" PUBLIC "${AT3}")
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
add_library(host STATIC ${HOST_SOURCES} platform_files.cpp disc_files.cpp save_files.cpp)
target_include_directories(host BEFORE PRIVATE shim PUBLIC "${HOST}" "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(host PUBLIC core at3)
target_compile_options(host PRIVATE -O3 -Wall -Wextra)

if(ANDROID)
    add_library(eva2 SHARED engine.cpp jni.cpp audio.cpp overlay.cpp controls.cpp touchpad.cpp story.cpp)
    target_compile_definitions(eva2 PRIVATE PSPWEB_GUEST_PATH="disc0:/PSP_GAME/SYSDIR/EBOOT.BIN")
    target_compile_options(eva2 PRIVATE -O3 -Wall -Wextra)
    target_link_libraries(eva2 PRIVATE host game core at3 android log aaudio EGL GLESv3 jnigraphics)
    target_link_options(eva2 PRIVATE -Wl,-z,max-page-size=16384 -Wl,--gc-sections -Wl,--icf=safe -Wl,-Bsymbolic -Wl,--no-undefined)
    if(EVA2_GAME_LTO)
        target_link_options(eva2 PRIVATE -flto=thin -Wl,--thinlto-jobs=2)
    endif()
endif()

# On the Mac: the app's controls against the browser version's scripts (tests/compare.cpp)
if(NOT ANDROID)
    set(GL_HEADERS "" CACHE PATH "A folder with GLES3 and KHR; the picture is drawn without them here")
    target_include_directories(host PUBLIC "${GL_HEADERS}")
    add_executable(compare tests/compare.cpp controls.cpp story.cpp)
    target_compile_options(compare PRIVATE -O2 -Wall -Wextra)
    target_link_libraries(compare PRIVATE host game core at3)
    target_link_options(compare PRIVATE -Wl,-undefined,dynamic_lookup)
endif()
