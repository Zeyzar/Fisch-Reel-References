plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "cc.zeyzar.fischmacro"
    compileSdk = 35
    defaultConfig {
        applicationId = "cc.zeyzar.fischmacro"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }
}
