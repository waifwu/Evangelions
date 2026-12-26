cmake_minimum_required(VERSION 3.22)
project(eva2_mac C CXX OBJCXX)

# The engine of the Mac app: the browser version's translated game and host code, the parts the Android app has in place
# of the browser's, and the Mac's own around them. The first two stay in their places and are only read.
set(PORT "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_psp/psp-web-recomp" CACHE PATH "The browser version's port")
set(PHONE "${CMAKE_CURRENT_SOURCE_DIR}/../../eva2_android" CACHE PATH "The Android app")
set(ANGLE "${CMAKE_CURRENT_SOURCE_DIR}/../third_party/angle")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_compile_options(-mcpu=apple-m1 -fvisibility=hidden -fvisibility-inlines-hidden)

set(CORE "${PORT}/PSPRecomp")
set(GAME "${PORT}/profile/generated/eva2psp")
set(HOST "${CMAKE_BINARY_DIR}/host")
execute_process(COMMAND python3 "${PHONE}/tools/carry_over.py" "${PORT}/profile/host" "${HOST}" RESULT_VARIABLE failed)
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
add_library(host STATIC ${HOST_SOURCES} "${PHONE}/native/platform_files.cpp" "${PHONE}/native/disc_files.cpp" "${PHONE}/native/save_files.cpp")
# This folder first: its thread.hpp stands in for the phone's.
target_include_directories(host BEFORE PRIVATE "${PHONE}/native/shim" PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}" "${HOST}" "${PHONE}/native" "${ANGLE}/include")
target_link_libraries(host PUBLIC core at3)
target_compile_options(host PRIVATE -O3 -Wall -Wextra)

# desk.cpp builds on the inside of the phone's controls.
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
add_library(controls STATIC "${CMAKE_BINARY_DIR}/phone/controls.cpp" desk.cpp "${PHONE}/native/story.cpp")
target_include_directories(controls BEFORE PUBLIC "${CMAKE_BINARY_DIR}/phone" "${CMAKE_CURRENT_SOURCE_DIR}" "${PHONE}/native")
target_compile_options(controls PRIVATE -O3 -Wall -Wextra)

add_library(eva2 STATIC engine.mm audio.cpp)
target_compile_options(eva2 PRIVATE -O3 -Wall -Wextra "$<$<COMPILE_LANGUAGE:OBJCXX>:-fobjc-arc>")
target_link_libraries(eva2 PUBLIC controls host game core at3)

# The controls against the browser version's scripts (tests/compare.cpp). It draws nothing.
add_executable(compare EXCLUDE_FROM_ALL ../tests/compare.cpp)
target_compile_options(compare PRIVATE -O2 -Wall -Wextra)
target_link_libraries(compare PRIVATE controls host game core at3)
target_link_options(compare PRIVATE -Wl,-undefined,dynamic_lookup)
