#pragma once

// OpenGL 3.3, which every graphics driver for Windows has, in place of the OpenGL ES 3.0 that the renderer (ge_gl.cpp) is
// written for. It uses nothing that the two do not share but for the first line of its shaders and glClearDepthf.
// <windows.h> is kept out: its macros would change names in the port's code.

#ifndef APIENTRY
#define APIENTRY __stdcall
#endif
#ifndef WINGDIAPI
#define WINGDIAPI __declspec(dllimport)
#endif
#include <GL/gl.h>
#include <GL/glext.h>

// Windows' own library ends at OpenGL 1.1; the rest is asked of the driver (wgl.cpp).
#define EVA2_GL(X) \
    X(PFNGLACTIVETEXTUREPROC, glActiveTexture) X(PFNGLATTACHSHADERPROC, glAttachShader) X(PFNGLBINDBUFFERPROC, glBindBuffer) \
    X(PFNGLBINDFRAMEBUFFERPROC, glBindFramebuffer) X(PFNGLBINDSAMPLERPROC, glBindSampler) X(PFNGLBINDVERTEXARRAYPROC, glBindVertexArray) \
    X(PFNGLBLENDCOLORPROC, glBlendColor) X(PFNGLBLENDEQUATIONPROC, glBlendEquation) X(PFNGLBLITFRAMEBUFFERPROC, glBlitFramebuffer) \
    X(PFNGLBUFFERDATAPROC, glBufferData) X(PFNGLCHECKFRAMEBUFFERSTATUSPROC, glCheckFramebufferStatus) X(PFNGLCOMPILESHADERPROC, glCompileShader) \
    X(PFNGLCREATEPROGRAMPROC, glCreateProgram) X(PFNGLCREATESHADERPROC, glCreateShader) X(PFNGLDELETEBUFFERSPROC, glDeleteBuffers) \
    X(PFNGLDELETEFRAMEBUFFERSPROC, glDeleteFramebuffers) X(PFNGLDELETEPROGRAMPROC, glDeleteProgram) X(PFNGLDELETESAMPLERSPROC, glDeleteSamplers) \
    X(PFNGLDELETESHADERPROC, glDeleteShader) X(PFNGLDELETEVERTEXARRAYSPROC, glDeleteVertexArrays) X(PFNGLDRAWBUFFERSPROC, glDrawBuffers) \
    X(PFNGLENABLEVERTEXATTRIBARRAYPROC, glEnableVertexAttribArray) X(PFNGLFRAMEBUFFERTEXTURE2DPROC, glFramebufferTexture2D) \
    X(PFNGLGENBUFFERSPROC, glGenBuffers) X(PFNGLGENERATEMIPMAPPROC, glGenerateMipmap) X(PFNGLGENFRAMEBUFFERSPROC, glGenFramebuffers) \
    X(PFNGLGENSAMPLERSPROC, glGenSamplers) X(PFNGLGENVERTEXARRAYSPROC, glGenVertexArrays) X(PFNGLGETPROGRAMINFOLOGPROC, glGetProgramInfoLog) \
    X(PFNGLGETPROGRAMIVPROC, glGetProgramiv) X(PFNGLGETSHADERINFOLOGPROC, glGetShaderInfoLog) X(PFNGLGETSHADERIVPROC, glGetShaderiv) \
    X(PFNGLGETUNIFORMLOCATIONPROC, glGetUniformLocation) X(PFNGLLINKPROGRAMPROC, glLinkProgram) X(PFNGLMAPBUFFERRANGEPROC, glMapBufferRange) \
    X(PFNGLSAMPLERPARAMETERIPROC, glSamplerParameteri) \
    X(PFNGLSHADERSOURCEPROC, glShaderSource) X(PFNGLUNIFORM1FPROC, glUniform1f) X(PFNGLUNIFORM1IPROC, glUniform1i) \
    X(PFNGLUNIFORM2FPROC, glUniform2f) X(PFNGLUNIFORM2IPROC, glUniform2i) X(PFNGLUNIFORM3FPROC, glUniform3f) X(PFNGLUNIFORM4FPROC, glUniform4f) \
    X(PFNGLUNMAPBUFFERPROC, glUnmapBuffer) \
    X(PFNGLUSEPROGRAMPROC, glUseProgram) X(PFNGLVERTEXATTRIBPOINTERPROC, glVertexAttribPointer)

namespace eva2::gl {
#define EVA2_ONE(type, name) extern type name;
EVA2_GL(EVA2_ONE)
#undef EVA2_ONE
// The shaders begin with "#version 300 es"; everything after that line is the same in GLSL 3.30.
void shader_source(GLuint shader, GLsizei count, const GLchar *const *text, const GLint *lengths);
} // namespace eva2::gl

#define glActiveTexture eva2::gl::glActiveTexture
#define glAttachShader eva2::gl::glAttachShader
#define glBindBuffer eva2::gl::glBindBuffer
#define glBindFramebuffer eva2::gl::glBindFramebuffer
#define glBindSampler eva2::gl::glBindSampler
#define glBindVertexArray eva2::gl::glBindVertexArray
#define glBlendColor eva2::gl::glBlendColor
#define glBlendEquation eva2::gl::glBlendEquation
#define glBlitFramebuffer eva2::gl::glBlitFramebuffer
#define glBufferData eva2::gl::glBufferData
#define glCheckFramebufferStatus eva2::gl::glCheckFramebufferStatus
#define glCompileShader eva2::gl::glCompileShader
#define glCreateProgram eva2::gl::glCreateProgram
#define glCreateShader eva2::gl::glCreateShader
#define glDeleteBuffers eva2::gl::glDeleteBuffers
#define glDeleteFramebuffers eva2::gl::glDeleteFramebuffers
#define glDeleteProgram eva2::gl::glDeleteProgram
#define glDeleteSamplers eva2::gl::glDeleteSamplers
#define glDeleteShader eva2::gl::glDeleteShader
#define glDeleteVertexArrays eva2::gl::glDeleteVertexArrays
#define glDrawBuffers eva2::gl::glDrawBuffers
#define glEnableVertexAttribArray eva2::gl::glEnableVertexAttribArray
#define glFramebufferTexture2D eva2::gl::glFramebufferTexture2D
#define glGenBuffers eva2::gl::glGenBuffers
#define glGenerateMipmap eva2::gl::glGenerateMipmap
#define glGenFramebuffers eva2::gl::glGenFramebuffers
#define glGenSamplers eva2::gl::glGenSamplers
#define glGenVertexArrays eva2::gl::glGenVertexArrays
#define glGetProgramInfoLog eva2::gl::glGetProgramInfoLog
#define glGetProgramiv eva2::gl::glGetProgramiv
#define glGetShaderInfoLog eva2::gl::glGetShaderInfoLog
#define glGetShaderiv eva2::gl::glGetShaderiv
#define glGetUniformLocation eva2::gl::glGetUniformLocation
#define glLinkProgram eva2::gl::glLinkProgram
#define glMapBufferRange eva2::gl::glMapBufferRange
#define glSamplerParameteri eva2::gl::glSamplerParameteri
#define glShaderSource eva2::gl::shader_source
#define glUniform1f eva2::gl::glUniform1f
#define glUniform1i eva2::gl::glUniform1i
#define glUniform2f eva2::gl::glUniform2f
#define glUniform2i eva2::gl::glUniform2i
#define glUniform3f eva2::gl::glUniform3f
#define glUniform4f eva2::gl::glUniform4f
#define glUnmapBuffer eva2::gl::glUnmapBuffer
#define glUseProgram eva2::gl::glUseProgram
#define glVertexAttribPointer eva2::gl::glVertexAttribPointer
#define glClearDepthf(depth) glClearDepth(static_cast<double>(depth))
