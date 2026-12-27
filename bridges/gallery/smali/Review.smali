.class public Lcom/coloros/gallery3d/Review;
.super Landroid/app/Activity;

.method public constructor <init>()V
    .registers 1
    invoke-direct {p0}, Landroid/app/Activity;-><init>()V
    return-void
.end method

# Try one gallery (null = whatever handles it). Returns false when it is absent.
.method private view(Ljava/lang/String;)Z
    .registers 6
    new-instance v0, Landroid/content/Intent;
    const-string v1, "android.intent.action.VIEW"
    invoke-direct {v0, v1}, Landroid/content/Intent;-><init>(Ljava/lang/String;)V
    invoke-virtual {p0}, Lcom/coloros/gallery3d/Review;->getIntent()Landroid/content/Intent;
    move-result-object v1
    invoke-virtual {v1}, Landroid/content/Intent;->getData()Landroid/net/Uri;
    move-result-object v2
    invoke-virtual {v1}, Landroid/content/Intent;->getType()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v0, v2, v1}, Landroid/content/Intent;->setDataAndType(Landroid/net/Uri;Ljava/lang/String;)Landroid/content/Intent;
    invoke-virtual {v0, p1}, Landroid/content/Intent;->setPackage(Ljava/lang/String;)Landroid/content/Intent;
    const-string v1, "from_MiuiCamera"
    const/4 v2, 0x1
    invoke-virtual {v0, v1, v2}, Landroid/content/Intent;->putExtra(Ljava/lang/String;Z)Landroid/content/Intent;
    :try_start
    invoke-virtual {p0, v0}, Lcom/coloros/gallery3d/Review;->startActivity(Landroid/content/Intent;)V
    :try_end
    .catch Landroid/content/ActivityNotFoundException; {:try_start .. :try_end} :absent
    return v2
    :absent
    move-exception v0
    const/4 v0, 0x0
    return v0
.end method

.method protected onCreate(Landroid/os/Bundle;)V
    .registers 3
    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V
    const-string v0, "com.miui.gallery"
    invoke-direct {p0, v0}, Lcom/coloros/gallery3d/Review;->view(Ljava/lang/String;)Z
    move-result v0
    if-nez v0, :done
    const-string v0, "com.google.android.apps.photos"
    invoke-direct {p0, v0}, Lcom/coloros/gallery3d/Review;->view(Ljava/lang/String;)Z
    move-result v0
    if-nez v0, :done
    const/4 v0, 0x0
    invoke-direct {p0, v0}, Lcom/coloros/gallery3d/Review;->view(Ljava/lang/String;)Z
    :done
    invoke-virtual {p0}, Lcom/coloros/gallery3d/Review;->finish()V
    return-void
.end method
