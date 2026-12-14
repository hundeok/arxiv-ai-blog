-keepattributes *Annotation*, Signature, InnerClasses, EnclosingMethod
-keep class com.hundeok.arxivdesk.model.** { *; }
-keepclassmembers class com.hundeok.arxivdesk.model.** {
    *** Companion;
    *** serializer();
}
-keep,includedescriptorclasses class com.hundeok.arxivdesk.model.**$$serializer { *; }
