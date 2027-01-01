# SPDX-License-Identifier: GPL-3.0-only
cmake_minimum_required(VERSION 3.24)
project(ScrapRollCollector VERSION 0.1.0 LANGUAGES CXX)
# This CommonLibF4 carries the addresses of 1.10.163, 1.10.984 and 1.11.x side by side, so one DLL serves both.
# -DCLF4=<github.com/Dear-Modding-FO4/commonlibf4 98f464a with submodules>  -DSPDLOG=<github.com/gabime/spdlog v1.16.0>
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreaded)
set(SPDLOG_USE_STD_FORMAT ON CACHE BOOL "" FORCE)
set(SPDLOG_WCHAR_SUPPORT ON CACHE BOOL "" FORCE)
add_compile_options(/EHsc /permissive- /utf-8 /bigobj /Zc:preprocessor /Zc:__cplusplus /wd4200 /wd4201 /wd4324)
# The names of source files end up in the DLL. Without the folders in front, they say nothing about the PC it was built on.
foreach(FOLDER ${CLF4} ${SPDLOG} ${CMAKE_CURRENT_SOURCE_DIR})
    file(TO_NATIVE_PATH "${FOLDER}/" FOLDER)
    add_compile_options("/d1trimfile:${FOLDER}")
endforeach()
add_compile_definitions(UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN COMMONLIB_RUNTIMECOUNT=3)
add_subdirectory(${SPDLOG} spdlog EXCLUDE_FROM_ALL)
file(GLOB_RECURSE SHARED ${CLF4}/lib/commonlib-shared/src/*.cpp)
file(GLOB_RECURSE LIBF4 ${CLF4}/src/*.cpp)
add_library(clshared STATIC ${SHARED})
target_include_directories(clshared PUBLIC ${CLF4}/lib/commonlib-shared/include PRIVATE ${CLF4}/lib/commonlib-shared/src)
target_precompile_headers(clshared PRIVATE ${CLF4}/lib/commonlib-shared/src/REX/PCH.h)
target_link_libraries(clshared PUBLIC spdlog::spdlog advapi32 bcrypt d3d11 d3dcompiler dbghelp dxgi ole32 shell32 user32 version ws2_32)
add_library(clf4 STATIC ${LIBF4})
target_include_directories(clf4 PUBLIC ${CLF4}/include)
target_precompile_headers(clf4 PRIVATE ${CLF4}/include/F4SE/Impl/PCH.h)
target_link_libraries(clf4 PUBLIC clshared)

option(SRC_DIAGNOSTICS "Export the per-frame measurements used by test/collect/follow.py" OFF)
add_library(ScrapRollCollector SHARED src/main.cpp)
target_link_libraries(ScrapRollCollector PRIVATE clf4)
if(SRC_DIAGNOSTICS)
    target_sources(ScrapRollCollector PRIVATE src/fault.cpp)
    target_compile_definitions(ScrapRollCollector PRIVATE SRC_DIAGNOSTICS)
endif()

# Motion math only. Runs without the game.
add_executable(follow_test EXCLUDE_FROM_ALL src/follow_test.cpp)
