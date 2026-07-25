# Build instructions (native part)

This repository now includes native sandbox helpers and JNI glue.

To build the native library (Linux example):

  gcc -fPIC -I${JAVA_HOME}/include -I${JAVA_HOME}/include/linux -shared \
    src/vram_wrap.c src/save_fixedsize.c src/vram_sandbox.c jni/NineSandbox.c -o libnine.so

If you need SDL-based graphics/audio integration, add those sources and link with `-lSDL2`.

After building, place libnine.so on java.library.path and use the Java class `NineSandbox`.
