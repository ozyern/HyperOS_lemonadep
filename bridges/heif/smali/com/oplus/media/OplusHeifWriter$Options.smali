.class public Lcom/oplus/media/OplusHeifWriter$Options;
.super Ljava/lang/Object;
.source "OplusHeifWriter.java"


# annotations
.annotation system Ldalvik/annotation/EnclosingClass;
    value = Lcom/oplus/media/OplusHeifWriter;
.end annotation

.annotation system Ldalvik/annotation/InnerClass;
    accessFlags = 0x9
    name = "Options"
.end annotation


# instance fields
.field public fileExtender:[B

.field public gainmapFd:Ljava/io/FileDescriptor;

.field public mcroVideoPresentationTimestampUs:J

.field public videoFd:Ljava/io/FileDescriptor;

.field public xmpData:Ljava/lang/String;


# direct methods
.method public constructor <init>()V
    .registers 1

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method
