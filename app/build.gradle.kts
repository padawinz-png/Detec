plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// CI sets BUILD_NUMBER (the GitHub Actions run number). The in-app updater
// compares this number with the newest GitHub release tag (build-<number>).
val buildNumber = (System.getenv("BUILD_NUMBER") ?: "1").toInt()

// APK files come out as casefile-debug.apk
base.archivesName.set("casefile")

android {
    namespace = "com.detec.game"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.detec.game"
        minSdk = 26
        targetSdk = 35
        versionCode = buildNumber
        versionName = "0.1.$buildNumber"
        buildConfigField("String", "UPDATE_REPO", "\"padawinz-png/detec\"")
    }

    signingConfigs {
        // A shared debug key lives in the repo so every build (CI or local) has the
        // same signature. Android refuses to install an update signed with another key.
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    buildTypes {
        debug {
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    testOptions {
        unitTests.isIncludeAndroidResources = true
    }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")   // the real thing, so case files can be tested without a device
    testImplementation("org.robolectric:robolectric:4.14.1")
}
