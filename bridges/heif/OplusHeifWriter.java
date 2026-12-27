package com.oplus.media;

import android.graphics.Bitmap;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.graphics.YuvImage;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.nio.ByteBuffer;

/** ColorOS's native HEIF writer cannot be loaded here. Save the same frame as JPEG
 *  (galleries go by content, not by name), so the HEIF switch never loses a photo. */
public class OplusHeifWriter {
    public static final int COLOR_FMT_YUV420Planar = 0;
    public static final int COLOR_FMT_P010 = 1;
    public static final int COLOR_FMT_RGBA8888 = 2;
    public static final int COLOR_FMT_NV12 = 3;
    public static final int COLOR_FMT_NV21 = 4;
    public static final int COLOR_FMT_MAX = 5;
    private static final String TAG = "OplusHeifWriter";
    private int width, height, stride, scanline, format, quality;

    public static class Options {
        public byte[] fileExtender;
        public FileDescriptor gainmapFd;
        public long mcroVideoPresentationTimestampUs;
        public FileDescriptor videoFd;
        public String xmpData;
    }

    public boolean createPrimaryImage(int w, int h, int st, int sl, int fmt, int q, int rotation) {
        if (w <= 0 || h <= 0 || st <= 0 || sl <= 0 || fmt < 0 || fmt >= COLOR_FMT_MAX || q <= 0 || q > 100) {
            return false;
        }
        width = w; height = h; stride = st; scanline = sl; format = fmt; quality = q;
        return true;
    }

    public void destory() { }

    public boolean processPrimaryImage(byte[] data, byte[] exif, FileDescriptor fd) {
        try {
            ByteArrayOutputStream jpeg = new ByteArrayOutputStream(data.length / 8);
            if (format == COLOR_FMT_RGBA8888) {
                Bitmap b = Bitmap.createBitmap(stride, scanline, Bitmap.Config.ARGB_8888);
                b.copyPixelsFromBuffer(ByteBuffer.wrap(data));
                if (stride != width || scanline != height) b = Bitmap.createBitmap(b, 0, 0, width, height);
                b.compress(Bitmap.CompressFormat.JPEG, quality, jpeg);
            } else {
                byte[] nv21 = format == COLOR_FMT_NV21 ? data : toNv21(data);
                // Chroma starts after `scanline` rows, so that is the image height here.
                int[] strides = format == COLOR_FMT_NV21 ? new int[] {stride, stride} : null;
                int w = format == COLOR_FMT_NV21 ? stride : width;
                int h = format == COLOR_FMT_NV21 ? scanline : height & ~1;
                new YuvImage(nv21, ImageFormat.NV21, w & ~1, h, strides)
                        .compressToJpeg(new Rect(0, 0, width & ~1, height & ~1), quality, jpeg);
            }
            return write(jpeg.toByteArray(), exif, fd);
        } catch (Throwable t) {
            Log.e(TAG, "could not save the photo", t);
            return false;
        }
    }

    public boolean processPrimaryLivePhoto(byte[] data, byte[] exif, FileDescriptor fd, Options o) {
        return processPrimaryImage(data, exif, fd);
    }

    public boolean processPrimaryLivePhoto(Bitmap b, byte[] exif, FileDescriptor fd, Options o) {
        try {
            ByteArrayOutputStream jpeg = new ByteArrayOutputStream();
            b.compress(Bitmap.CompressFormat.JPEG, quality > 0 ? quality : 95, jpeg);
            return write(jpeg.toByteArray(), exif, fd);
        } catch (Throwable t) {
            Log.e(TAG, "could not save the photo", t);
            return false;
        }
    }

    /** I420, NV12 or P010 with padding -> packed NV21. */
    private byte[] toNv21(byte[] in) {
        int w = width & ~1, h = height & ~1;
        byte[] out = new byte[w * h * 3 / 2];
        int px = format == COLOR_FMT_P010 ? 2 : 1;
        int row = px == 2 && in.length >= stride * scanline * 3 ? stride * 2 : stride;
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) out[y * w + x] = in[y * row + x * px + px - 1];
        }
        int uv = row * scanline, o = w * h;
        for (int y = 0; y < h / 2; y++) {
            for (int x = 0; x < w / 2; x++) {
                int u, v;
                if (format == COLOR_FMT_YUV420Planar) {
                    u = uv + y * (row / 2) + x;
                    v = u + (row / 2) * (scanline / 2);
                } else {
                    u = uv + y * row + 2 * x * px + px - 1;
                    v = u + px;
                }
                out[o++] = in[v];
                out[o++] = in[u];
            }
        }
        return out;
    }

    /** exif is the bare TIFF block; it goes in as the JPEG's APP1 segment. */
    private static boolean write(byte[] jpeg, byte[] exif, FileDescriptor fd) throws java.io.IOException {
        if (jpeg.length < 4) return false;
        FileOutputStream out = new FileOutputStream(fd);
        int at = 0;
        if (exif != null && exif.length > 0 && exif.length <= 65527) {
            int n = exif.length + 8;
            out.write(new byte[] {(byte) 0xff, (byte) 0xd8, (byte) 0xff, (byte) 0xe1, (byte) (n >> 8), (byte) n,
                    'E', 'x', 'i', 'f', 0, 0});
            out.write(exif);
            at = 2;
        }
        out.write(jpeg, at, jpeg.length - at);
        out.flush();
        return true;
    }
}
