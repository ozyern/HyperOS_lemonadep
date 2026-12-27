.class public Lcom/oplus/media/OplusHeifWriter;
.super Ljava/lang/Object;
.source "OplusHeifWriter.java"


# annotations
.annotation system Ldalvik/annotation/MemberClasses;
    value = {
        Lcom/oplus/media/OplusHeifWriter$Options;
    }
.end annotation


# static fields
.field public static final COLOR_FMT_MAX:I = 0x5

.field public static final COLOR_FMT_NV12:I = 0x3

.field public static final COLOR_FMT_NV21:I = 0x4

.field public static final COLOR_FMT_P010:I = 0x1

.field public static final COLOR_FMT_RGBA8888:I = 0x2

.field public static final COLOR_FMT_YUV420Planar:I = 0x0

.field private static final TAG:Ljava/lang/String; = "OplusHeifWriter"


# instance fields
.field private format:I

.field private height:I

.field private quality:I

.field private scanline:I

.field private stride:I

.field private width:I


# direct methods
.method public constructor <init>()V
    .registers 1

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private toNv21([B)[B
    .registers 19

    move-object/from16 v0, p0

    move-object/from16 v1, p1

    iget v2, v0, Lcom/oplus/media/OplusHeifWriter;->width:I

    and-int/lit8 v2, v2, -0x2

    iget v3, v0, Lcom/oplus/media/OplusHeifWriter;->height:I

    and-int/lit8 v3, v3, -0x2

    mul-int v4, v2, v3

    mul-int/lit8 v5, v4, 0x3

    const/4 v6, 0x2

    div-int/2addr v5, v6

    new-array v5, v5, [B

    iget v7, v0, Lcom/oplus/media/OplusHeifWriter;->format:I

    const/4 v8, 0x1

    if-ne v7, v8, :cond_1b

    move v7, v6

    goto :goto_1c

    :cond_1b
    move v7, v8

    :goto_1c
    if-ne v7, v6, :cond_2c

    array-length v9, v1

    iget v10, v0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    iget v11, v0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    mul-int/2addr v10, v11

    mul-int/lit8 v10, v10, 0x3

    if-lt v9, v10, :cond_2c

    iget v9, v0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    mul-int/2addr v9, v6

    goto :goto_2e

    :cond_2c
    iget v9, v0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    :goto_2e
    const/4 v10, 0x0

    move v11, v10

    :goto_30
    if-ge v11, v3, :cond_49

    move v12, v10

    :goto_33
    if-ge v12, v2, :cond_46

    mul-int v13, v11, v2

    add-int/2addr v13, v12

    mul-int v14, v11, v9

    mul-int v15, v12, v7

    add-int/2addr v14, v15

    add-int/2addr v14, v7

    sub-int/2addr v14, v8

    aget-byte v14, v1, v14

    aput-byte v14, v5, v13

    add-int/lit8 v12, v12, 0x1

    goto :goto_33

    :cond_46
    add-int/lit8 v11, v11, 0x1

    goto :goto_30

    :cond_49
    iget v11, v0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    mul-int/2addr v11, v9

    move v12, v10

    :goto_4d
    div-int/lit8 v13, v3, 0x2

    if-ge v12, v13, :cond_8d

    move v13, v10

    :goto_52
    div-int/lit8 v14, v2, 0x2

    if-ge v13, v14, :cond_88

    iget v14, v0, Lcom/oplus/media/OplusHeifWriter;->format:I

    if-nez v14, :cond_69

    div-int/lit8 v14, v9, 0x2

    mul-int v15, v12, v14

    add-int/2addr v15, v11

    add-int/2addr v15, v13

    move/from16 v16, v6

    iget v6, v0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    div-int/lit8 v6, v6, 0x2

    mul-int/2addr v14, v6

    add-int/2addr v14, v15

    goto :goto_77

    :cond_69
    move/from16 v16, v6

    mul-int v6, v12, v9

    add-int/2addr v6, v11

    mul-int/lit8 v14, v13, 0x2

    mul-int/2addr v14, v7

    add-int/2addr v6, v14

    add-int/2addr v6, v7

    add-int/lit8 v15, v6, -0x1

    add-int v14, v15, v7

    :goto_77
    add-int/lit8 v6, v4, 0x1

    aget-byte v14, v1, v14

    aput-byte v14, v5, v4

    add-int/lit8 v4, v6, 0x1

    aget-byte v14, v1, v15

    aput-byte v14, v5, v6

    add-int/lit8 v13, v13, 0x1

    move/from16 v6, v16

    goto :goto_52

    :cond_88
    move/from16 v16, v6

    add-int/lit8 v12, v12, 0x1

    goto :goto_4d

    :cond_8d
    return-object v5
.end method

.method private static write([B[BLjava/io/FileDescriptor;)Z
    .registers 13
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation

    array-length v0, p0

    const/4 v1, 0x0

    const/4 v2, 0x4

    if-ge v0, v2, :cond_6

    return v1

    :cond_6
    new-instance v0, Ljava/io/FileOutputStream;

    invoke-direct {v0, p2}, Ljava/io/FileOutputStream;-><init>(Ljava/io/FileDescriptor;)V

    nop

    const/4 p2, 0x1

    if-eqz p1, :cond_5b

    array-length v3, p1

    if-lez v3, :cond_5b

    array-length v3, p1

    const v4, 0xfff7

    if-gt v3, v4, :cond_5b

    array-length v3, p1

    const/16 v4, 0x8

    add-int/2addr v3, v4

    shr-int/lit8 v5, v3, 0x8

    int-to-byte v5, v5

    int-to-byte v3, v3

    const/16 v6, 0xc

    new-array v6, v6, [B

    const/4 v7, -0x1

    aput-byte v7, v6, v1

    const/16 v8, -0x28

    aput-byte v8, v6, p2

    const/4 v8, 0x2

    aput-byte v7, v6, v8

    const/16 v7, -0x1f

    const/4 v9, 0x3

    aput-byte v7, v6, v9

    aput-byte v5, v6, v2

    const/4 v2, 0x5

    aput-byte v3, v6, v2

    const/16 v2, 0x45

    const/4 v3, 0x6

    aput-byte v2, v6, v3

    const/16 v2, 0x78

    const/4 v3, 0x7

    aput-byte v2, v6, v3

    const/16 v2, 0x69

    aput-byte v2, v6, v4

    const/16 v2, 0x66

    const/16 v3, 0x9

    aput-byte v2, v6, v3

    const/16 v2, 0xa

    aput-byte v1, v6, v2

    const/16 v2, 0xb

    aput-byte v1, v6, v2

    invoke-virtual {v0, v6}, Ljava/io/FileOutputStream;->write([B)V

    invoke-virtual {v0, p1}, Ljava/io/FileOutputStream;->write([B)V

    move v1, v8

    :cond_5b
    array-length p1, p0

    sub-int/2addr p1, v1

    invoke-virtual {v0, p0, v1, p1}, Ljava/io/FileOutputStream;->write([BII)V

    invoke-virtual {v0}, Ljava/io/FileOutputStream;->flush()V

    return p2
.end method


# virtual methods
.method public createPrimaryImage(IIIIIII)Z
    .registers 8

    if-lez p1, :cond_22

    if-lez p2, :cond_22

    if-lez p3, :cond_22

    if-lez p4, :cond_22

    if-ltz p5, :cond_22

    const/4 p7, 0x5

    if-ge p5, p7, :cond_22

    if-lez p6, :cond_22

    const/16 p7, 0x64

    if-le p6, p7, :cond_14

    goto :goto_22

    :cond_14
    iput p1, p0, Lcom/oplus/media/OplusHeifWriter;->width:I

    iput p2, p0, Lcom/oplus/media/OplusHeifWriter;->height:I

    iput p3, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    iput p4, p0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    iput p5, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    iput p6, p0, Lcom/oplus/media/OplusHeifWriter;->quality:I

    const/4 p1, 0x1

    return p1

    :cond_22
    :goto_22
    const/4 p1, 0x0

    return p1
.end method

.method public destory()V
    .registers 1

    return-void
.end method

.method public processPrimaryImage([B[BLjava/io/FileDescriptor;)Z
    .registers 14

    const/4 v1, 0x0

    :try_start_1
    new-instance v0, Ljava/io/ByteArrayOutputStream;

    array-length v2, p1

    div-int/lit8 v2, v2, 0x8

    invoke-direct {v0, v2}, Ljava/io/ByteArrayOutputStream;-><init>(I)V

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    const/4 v3, 0x2

    if-ne v2, v3, :cond_3b

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    sget-object v4, Landroid/graphics/Bitmap$Config;->ARGB_8888:Landroid/graphics/Bitmap$Config;

    invoke-static {v2, v3, v4}, Landroid/graphics/Bitmap;->createBitmap(IILandroid/graphics/Bitmap$Config;)Landroid/graphics/Bitmap;

    move-result-object v2

    invoke-static {p1}, Ljava/nio/ByteBuffer;->wrap([B)Ljava/nio/ByteBuffer;

    move-result-object p1

    invoke-virtual {v2, p1}, Landroid/graphics/Bitmap;->copyPixelsFromBuffer(Ljava/nio/Buffer;)V

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->width:I

    if-ne p1, v3, :cond_2b

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->height:I

    if-eq p1, v3, :cond_33

    :cond_2b
    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->width:I

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->height:I

    invoke-static {v2, v1, v1, p1, v3}, Landroid/graphics/Bitmap;->createBitmap(Landroid/graphics/Bitmap;IIII)Landroid/graphics/Bitmap;

    move-result-object v2

    :cond_33
    sget-object p1, Landroid/graphics/Bitmap$CompressFormat;->JPEG:Landroid/graphics/Bitmap$CompressFormat;

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->quality:I

    invoke-virtual {v2, p1, v3, v0}, Landroid/graphics/Bitmap;->compress(Landroid/graphics/Bitmap$CompressFormat;ILjava/io/OutputStream;)Z

    goto :goto_85

    :cond_3b
    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    const/4 v3, 0x4

    if-ne v2, v3, :cond_41

    goto :goto_45

    :cond_41
    invoke-direct {p0, p1}, Lcom/oplus/media/OplusHeifWriter;->toNv21([B)[B

    move-result-object p1

    :goto_45
    move-object v5, p1

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    if-ne p1, v3, :cond_53

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    filled-new-array {p1, v2}, [I

    move-result-object p1

    goto :goto_54

    :cond_53
    const/4 p1, 0x0

    :goto_54
    move-object v9, p1

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    if-ne p1, v3, :cond_5c

    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->stride:I

    goto :goto_5e

    :cond_5c
    iget p1, p0, Lcom/oplus/media/OplusHeifWriter;->width:I

    :goto_5e
    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->format:I

    if-ne v2, v3, :cond_65

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->scanline:I

    goto :goto_69

    :cond_65
    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->height:I

    and-int/lit8 v2, v2, -0x2

    :goto_69
    move v8, v2

    new-instance v4, Landroid/graphics/YuvImage;

    const/16 v6, 0x11

    and-int/lit8 v7, p1, -0x2

    invoke-direct/range {v4 .. v9}, Landroid/graphics/YuvImage;-><init>([BIII[I)V

    new-instance p1, Landroid/graphics/Rect;

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->width:I

    and-int/lit8 v2, v2, -0x2

    iget v3, p0, Lcom/oplus/media/OplusHeifWriter;->height:I

    and-int/lit8 v3, v3, -0x2

    invoke-direct {p1, v1, v1, v2, v3}, Landroid/graphics/Rect;-><init>(IIII)V

    iget v2, p0, Lcom/oplus/media/OplusHeifWriter;->quality:I

    invoke-virtual {v4, p1, v2, v0}, Landroid/graphics/YuvImage;->compressToJpeg(Landroid/graphics/Rect;ILjava/io/OutputStream;)Z

    :goto_85
    invoke-virtual {v0}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B

    move-result-object p1

    invoke-static {p1, p2, p3}, Lcom/oplus/media/OplusHeifWriter;->write([B[BLjava/io/FileDescriptor;)Z

    move-result p1
    :try_end_8d
    .catchall {:try_start_1 .. :try_end_8d} :catchall_8e

    return p1

    :catchall_8e
    move-exception v0

    move-object p1, v0

    const-string p2, "OplusHeifWriter"

    const-string p3, "could not save the photo"

    invoke-static {p2, p3, p1}, Landroid/util/Log;->e(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I

    return v1
.end method

.method public processPrimaryLivePhoto(Landroid/graphics/Bitmap;[BLjava/io/FileDescriptor;Lcom/oplus/media/OplusHeifWriter$Options;)Z
    .registers 7

    :try_start_0
    new-instance p4, Ljava/io/ByteArrayOutputStream;

    invoke-direct {p4}, Ljava/io/ByteArrayOutputStream;-><init>()V

    sget-object v0, Landroid/graphics/Bitmap$CompressFormat;->JPEG:Landroid/graphics/Bitmap$CompressFormat;

    iget v1, p0, Lcom/oplus/media/OplusHeifWriter;->quality:I

    if-lez v1, :cond_e

    iget v1, p0, Lcom/oplus/media/OplusHeifWriter;->quality:I

    goto :goto_10

    :cond_e
    const/16 v1, 0x5f

    :goto_10
    invoke-virtual {p1, v0, v1, p4}, Landroid/graphics/Bitmap;->compress(Landroid/graphics/Bitmap$CompressFormat;ILjava/io/OutputStream;)Z

    invoke-virtual {p4}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B

    move-result-object p1

    invoke-static {p1, p2, p3}, Lcom/oplus/media/OplusHeifWriter;->write([B[BLjava/io/FileDescriptor;)Z

    move-result p1
    :try_end_1b
    .catchall {:try_start_0 .. :try_end_1b} :catchall_1c

    return p1

    :catchall_1c
    move-exception p1

    const-string p2, "OplusHeifWriter"

    const-string p3, "could not save the photo"

    invoke-static {p2, p3, p1}, Landroid/util/Log;->e(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I

    const/4 p1, 0x0

    return p1
.end method

.method public processPrimaryLivePhoto([B[BLjava/io/FileDescriptor;Lcom/oplus/media/OplusHeifWriter$Options;)Z
    .registers 5

    invoke-virtual {p0, p1, p2, p3}, Lcom/oplus/media/OplusHeifWriter;->processPrimaryImage([B[BLjava/io/FileDescriptor;)Z

    move-result p1

    return p1
.end method
