cmake_minimum_required(VERSION 3.15)
project(ai_api_cpp)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 使用 FetchContent 自动下载 cpr 库（无需手动安装）
include(FetchContent)
FetchContent_Declare(
    cpr
    GIT_REPOSITORY https://github.com/libcpr/cpr.git
    GIT_TAG 1.10.5
)
FetchContent_MakeAvailable(cpr)

add_executable(ai_chat main.cpp)
target_link_libraries(ai_chat PRIVATE cpr::cpr)
