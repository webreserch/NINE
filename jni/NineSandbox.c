/* JNI glue for NineSandbox native methods */
#include <jni.h>
#include "vram_sandbox.h"
#include <stdlib.h>
#include <errno.h>

JNIEXPORT jint JNICALL Java_NineSandbox_writeSandbox(JNIEnv *env, jclass cls, jint sid, jbyteArray data, jint off, jint len)
{
    (void)cls;
    if (!data) return -1;
    if (off < 0 || len < 0) return -1;
    jsize arr_len = (*env)->GetArrayLength(env, data);
    if (off + len > arr_len) return -1;
    jbyte *buf = (*env)->GetByteArrayElements(env, data, NULL);
    if (!buf) return -1;
    int rc = sandbox_write((int)sid, (const void*)(buf + off), (uint32_t)0, (size_t)len);
    (*env)->ReleaseByteArrayElements(env, data, buf, JNI_ABORT);
    return rc == 0 ? 0 : -1;
}

JNIEXPORT jint JNICALL Java_NineSandbox_readSandbox(JNIEnv *env, jclass cls, jint sid, jbyteArray dest, jint off, jint len)
{
    (void)cls;
    if (!dest) return -1;
    if (off < 0 || len < 0) return -1;
    jsize arr_len = (*env)->GetArrayLength(env, dest);
    if (off + len > arr_len) return -1;
    jbyte *buf = (*env)->GetByteArrayElements(env, dest, NULL);
    if (!buf) return -1;
    int rc = sandbox_read((int)sid, (void*)(buf + off), (uint32_t)0, (size_t)len);
    (*env)->ReleaseByteArrayElements(env, dest, buf, 0); /* commit changes */
    return rc == 0 ? 0 : -1;
}

JNIEXPORT jint JNICALL Java_NineSandbox_saveSandbox(JNIEnv *env, jclass cls, jint sid, jstring path)
{
    (void)cls;
    if (!path) return -1;
    const char *cpath = (*env)->GetStringUTFChars(env, path, NULL);
    if (!cpath) return -1;
    int rc = sandbox_save((int)sid, cpath);
    (*env)->ReleaseStringUTFChars(env, path, cpath);
    return rc == 0 ? 0 : -1;
}

JNIEXPORT jint JNICALL Java_NineSandbox_loadSandbox(JNIEnv *env, jclass cls, jint sid, jstring path)
{
    (void)cls;
    if (!path) return -1;
    const char *cpath = (*env)->GetStringUTFChars(env, path, NULL);
    if (!cpath) return -1;
    int rc = sandbox_load((int)sid, cpath);
    (*env)->ReleaseStringUTFChars(env, path, cpath);
    return rc == 0 ? 0 : -1;
}
