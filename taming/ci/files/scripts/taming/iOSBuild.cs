using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Batch-mode iOS player build used by the Taming GitHub Actions macOS workflow.
/// Pass the output directory with -buildPath (or -customBuildPath); the exported
/// Xcode project is written there and archived by the workflow.
/// Game identity (company, product, version, color space, .NET profile) comes
/// from the original Windows IL2CPP build's ProjectSettings.asset:
///   companyName    = Warumiyo
///   productName    = The Taming Massage Parlor - Arin Demo
///   bundleVersion  = 1.0.0
///   colorSpace     = Gamma (0)
///   apiCompatibilityLevel = .NET Framework (3)
///   activeInputHandler = Both (2)
/// </summary>
public static class iOSBuild
{
	private const string DefaultBundleId = "com.warumiyo.tamingmassageparlor";
	private const string DefaultVersion = "1.0.0";
	private const string DefaultBuildNumber = "1";
	private const string DefaultTargetOs = "15.0";
	private const string DefaultProductName = "The Taming Massage Parlor - Arin Demo";
	private const string DefaultCompanyName = "Warumiyo";

	// Original ProjectSettings.asset: defaultScreenOrientation 4 (AutoRotation),
	// 1920x1080 reference resolution and a 16:9 Letterbox16x9 runtime wrapper.
	// The game is authored for 16:9 landscape; enable the two landscape
	// orientations on iPhone/iPad.
	private const int ExpectedSceneCount = 9;

	/// <summary>
	/// Runs after the first import so PlayerSettings are persisted in
	/// ProjectSettings/ProjectSettings.asset before the build invocation.
	/// </summary>
	public static void PrepareProject()
	{
		try
		{
			string bundleId = Resolve("-bundleId", "IOS_BUNDLE_ID", DefaultBundleId);
			string version = Resolve("-bundleVersion", "IOS_BUNDLE_VERSION", DefaultVersion);
			string buildNumber = Resolve("-buildNumber", "IOS_BUILD_NUMBER", DefaultBuildNumber);
			string targetOs = Resolve("-targetOs", "IOS_TARGET_OS", DefaultTargetOs);
			string productName = Resolve("-productName", "IOS_PRODUCT_NAME", DefaultProductName);
			ConfigurePlayer(bundleId, version, buildNumber, targetOs, productName);
			ValidateBuildScenes();
			Debug.Log("[iOSBuild] Project settings prepared.");
		}
		catch (Exception exception)
		{
			Debug.LogError("[iOSBuild] Failed to prepare project settings: " + exception);
			Exit(1);
		}
	}

	public static void Build()
	{
		try
		{
			string buildPath = GetArgument("-customBuildPath");
			if (string.IsNullOrEmpty(buildPath))
			{
				buildPath = GetArgument("-buildPath");
			}
			if (string.IsNullOrEmpty(buildPath))
			{
				buildPath = Path.Combine("Builds", "iOS");
			}
			buildPath = Path.GetFullPath(buildPath);
			Directory.CreateDirectory(buildPath);

			string bundleId = Resolve("-bundleId", "IOS_BUNDLE_ID", DefaultBundleId);
			string version = Resolve("-bundleVersion", "IOS_BUNDLE_VERSION", DefaultVersion);
			string buildNumber = Resolve("-buildNumber", "IOS_BUILD_NUMBER", DefaultBuildNumber);
			string targetOs = Resolve("-targetOs", "IOS_TARGET_OS", DefaultTargetOs);
			string productName = Resolve("-productName", "IOS_PRODUCT_NAME", DefaultProductName);

			Debug.Log("[iOSBuild] Output: " + buildPath);
			Debug.Log("[iOSBuild] Bundle: " + bundleId + " " + version + " (" + buildNumber + ")");
			Debug.Log("[iOSBuild] Target OS: " + targetOs);
			Debug.Log("[iOSBuild] SDK: DeviceSDK");

			if (!EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.iOS, BuildTarget.iOS))
			{
				Debug.LogError("[iOSBuild] Could not switch the active build target to iOS. Is iOS Build Support installed?");
				Exit(1);
				return;
			}

			ConfigurePlayer(bundleId, version, buildNumber, targetOs, productName);
			string[] scenes = ValidateBuildScenes();
			Debug.Log("[iOSBuild] Scenes: " + string.Join(", ", scenes));

			BuildPlayerOptions options = new BuildPlayerOptions
			{
				scenes = scenes,
				locationPathName = buildPath,
				target = BuildTarget.iOS,
				targetGroup = BuildTargetGroup.iOS,
				options = BuildOptions.None
			};

			BuildReport report = BuildPipeline.BuildPlayer(options);
			BuildSummary summary = report.summary;
			Debug.Log(string.Format(
				"[iOSBuild] Result: {0}, errors: {1}, size: {2:N1} MB, time: {3}",
				summary.result,
				summary.totalErrors,
				summary.totalSize / (1024f * 1024f),
				summary.totalTime));

			if (summary.result != BuildResult.Succeeded)
			{
				Debug.LogError("[iOSBuild] Unity player build failed.");
				Exit(1);
				return;
			}

			string projectFile = Directory.GetDirectories(buildPath, "Unity-iPhone.xcodeproj", SearchOption.AllDirectories).FirstOrDefault();
			if (projectFile == null)
			{
				Debug.LogError("[iOSBuild] Build succeeded but Unity-iPhone.xcodeproj was not found under " + buildPath);
				Exit(1);
				return;
			}

			Debug.Log("[iOSBuild] Exported Xcode project: " + projectFile);
			Exit(0);
		}
		catch (Exception exception)
		{
			Debug.LogError("[iOSBuild] Unhandled exception: " + exception);
			Exit(1);
		}
	}

	private static string[] ValidateBuildScenes()
	{
		string[] scenes = EditorBuildSettings.scenes
			.Where(scene => scene.enabled)
			.Select(scene => scene.path)
			.ToArray();
		if (scenes.Length != ExpectedSceneCount)
		{
			throw new InvalidOperationException(
				"[iOSBuild] Expected " + ExpectedSceneCount + " enabled scenes in EditorBuildSettings.asset but found "
				+ scenes.Length + ": " + string.Join(", ", scenes));
		}
		string projectRoot = Path.GetDirectoryName(Application.dataPath);
		foreach (string scene in scenes)
		{
			// Batch mode is launched with cwd = repository workspace while the
			// Unity project lives in <workspace>/UnityProject, so a cwd-relative
			// File.Exists(scene) check produced false negatives. Resolve both
			// through the AssetDatabase (imported scene) and the project root.
			SceneAsset sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(scene);
			if (sceneAsset == null)
			{
				throw new FileNotFoundException("[iOSBuild] Build scene is not imported by Unity: " + scene);
			}
			string fullPath = Path.Combine(projectRoot, scene.Replace('/', Path.DirectorySeparatorChar));
			if (!File.Exists(fullPath))
			{
				throw new FileNotFoundException("[iOSBuild] Build scene is missing on disk: " + fullPath);
			}
		}
		return scenes;
	}

	private static void ConfigurePlayer(string bundleId, string version, string buildNumber, string targetOs, string productName)
	{
		PlayerSettings.companyName = DefaultCompanyName;
		PlayerSettings.productName = productName;
		PlayerSettings.bundleVersion = version;
		PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.iOS, bundleId);
		PlayerSettings.iOS.buildNumber = buildNumber;
		PlayerSettings.iOS.targetOSVersionString = targetOs;
		PlayerSettings.iOS.sdkVersion = iOSSdkVersion.DeviceSDK;
#if UNITY_2021_2_OR_NEWER
		EditorUserBuildSettings.iOSXcodeBuildConfig = XcodeBuildConfig.Release;
#endif
		PlayerSettings.iOS.targetDevice = iOSTargetDevice.iPhoneAndiPad;
		PlayerSettings.iOS.requiresFullScreen = true;
		PlayerSettings.statusBarHidden = true;

		PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
		PlayerSettings.allowedAutorotateToPortrait = false;
		PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
		PlayerSettings.allowedAutorotateToLandscapeLeft = true;
		PlayerSettings.allowedAutorotateToLandscapeRight = true;

		PlayerSettings.SetScriptingBackend(NamedBuildTarget.iOS, ScriptingImplementation.IL2CPP);
		PlayerSettings.SetArchitecture(NamedBuildTarget.iOS, 1);
		PlayerSettings.SetIl2CppCompilerConfiguration(NamedBuildTarget.iOS, Il2CppCompilerConfiguration.Release);
		// Original ProjectSettings: iPhoneStrippingLevel 0, stripEngineCode 0.
		PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.iOS, ManagedStrippingLevel.Disabled);
		PlayerSettings.stripEngineCode = false;
		PlayerSettings.allowUnsafeCode = true;
		PlayerSettings.usePlayerLog = true;

		// Original ProjectSettings: apiCompatibilityLevel 3 (.NET Framework).
		PlayerSettings.SetApiCompatibilityLevel(NamedBuildTarget.iOS, ApiCompatibilityLevel.NET_Unity_4_8);

		// Original ProjectSettings: m_ActiveColorSpace 0 (Gamma).
		PlayerSettings.colorSpace = ColorSpace.Gamma;
		PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.iOS, false);
		PlayerSettings.SetGraphicsAPIs(BuildTarget.iOS, new[] { GraphicsDeviceType.Metal });
		PlayerSettings.graphicsJobs = false;

		PlayerSettings.iOS.appleEnableAutomaticSigning = false;
		PlayerSettings.iOS.appleDeveloperTeamID = string.Empty;

		// Original ProjectSettings: m_ShowUnitySplashScreen 1, m_ShowUnitySplashLogo 1,
		// splash background (0.13725491, 0.12156863, 0.1254902, 1).
		PlayerSettings.SplashScreen.show = true;
		PlayerSettings.SplashScreen.showUnityLogo = true;
		PlayerSettings.SplashScreen.backgroundColor = new Color(0.13725491f, 0.12156863f, 0.1254902f, 1f);
		PlayerSettings.SplashScreen.unityLogoStyle = PlayerSettings.SplashScreen.UnityLogoStyle.LightOnDark;

		ConfigureIosTextureCompression();
		AssetDatabase.SaveAssets();
		VerifyConfiguredPlayer(bundleId, version, buildNumber, targetOs, productName);
	}

	private static void VerifyConfiguredPlayer(string bundleId, string version, string buildNumber, string targetOs, string productName)
	{
		List<string> failures = new List<string>();
		Action<string, object, object> expect = (name, actual, expected) =>
		{
			if (!object.Equals(actual, expected))
			{
				failures.Add(name + ": got '" + (actual ?? "<null>") + "', expected '" + (expected ?? "<null>") + "'");
			}
		};

		expect("companyName", PlayerSettings.companyName, DefaultCompanyName);
		expect("productName", PlayerSettings.productName, productName);
		expect("bundleVersion", PlayerSettings.bundleVersion, version);
		expect("applicationIdentifier(iOS)", PlayerSettings.GetApplicationIdentifier(NamedBuildTarget.iOS), bundleId);
		expect("iOS.buildNumber", PlayerSettings.iOS.buildNumber, buildNumber);
		expect("iOS.targetOSVersionString", PlayerSettings.iOS.targetOSVersionString, targetOs);
		expect("iOS.sdkVersion", PlayerSettings.iOS.sdkVersion, iOSSdkVersion.DeviceSDK);
		expect("iOS.targetDevice", PlayerSettings.iOS.targetDevice, iOSTargetDevice.iPhoneAndiPad);
		expect("iOS.requiresFullScreen", PlayerSettings.iOS.requiresFullScreen, true);
		expect("statusBarHidden", PlayerSettings.statusBarHidden, true);
		expect("defaultInterfaceOrientation", PlayerSettings.defaultInterfaceOrientation, UIOrientation.AutoRotation);
		expect("allowedAutorotateToPortrait", PlayerSettings.allowedAutorotateToPortrait, false);
		expect("allowedAutorotateToPortraitUpsideDown", PlayerSettings.allowedAutorotateToPortraitUpsideDown, false);
		expect("allowedAutorotateToLandscapeLeft", PlayerSettings.allowedAutorotateToLandscapeLeft, true);
		expect("allowedAutorotateToLandscapeRight", PlayerSettings.allowedAutorotateToLandscapeRight, true);
		expect("scriptingBackend(iOS)", PlayerSettings.GetScriptingBackend(NamedBuildTarget.iOS), ScriptingImplementation.IL2CPP);
		expect("architecture(iOS)", PlayerSettings.GetArchitecture(NamedBuildTarget.iOS), 1);
		expect("il2CppCompilerConfiguration(iOS)", PlayerSettings.GetIl2CppCompilerConfiguration(NamedBuildTarget.iOS), Il2CppCompilerConfiguration.Release);
		expect("managedStrippingLevel(iOS)", PlayerSettings.GetManagedStrippingLevel(NamedBuildTarget.iOS), ManagedStrippingLevel.Disabled);
		expect("stripEngineCode", PlayerSettings.stripEngineCode, false);
		expect("allowUnsafeCode", PlayerSettings.allowUnsafeCode, true);
		expect("usePlayerLog", PlayerSettings.usePlayerLog, true);
		expect("apiCompatibilityLevel(iOS)", PlayerSettings.GetApiCompatibilityLevel(NamedBuildTarget.iOS), ApiCompatibilityLevel.NET_Unity_4_8);
		expect("colorSpace", PlayerSettings.colorSpace, ColorSpace.Gamma);
		expect("useDefaultGraphicsAPIs(iOS)", PlayerSettings.GetUseDefaultGraphicsAPIs(BuildTarget.iOS), false);
		GraphicsDeviceType[] graphicsApis = PlayerSettings.GetGraphicsAPIs(BuildTarget.iOS);
		bool onlyMetal = graphicsApis != null && graphicsApis.Length == 1 && graphicsApis[0] == GraphicsDeviceType.Metal;
		expect("graphicsAPIs(iOS)", onlyMetal ? "Metal" : string.Join(",", graphicsApis ?? new GraphicsDeviceType[0]), "Metal");
		expect("iOS.appleEnableAutomaticSigning", PlayerSettings.iOS.appleEnableAutomaticSigning, false);
		expect("SplashScreen.show", PlayerSettings.SplashScreen.show, true);
		expect("SplashScreen.showUnityLogo", PlayerSettings.SplashScreen.showUnityLogo, true);
		expect("SplashScreen.unityLogoStyle", PlayerSettings.SplashScreen.unityLogoStyle, PlayerSettings.SplashScreen.UnityLogoStyle.LightOnDark);
#if UNITY_2021_2_OR_NEWER
		expect("iOSXcodeBuildConfig", EditorUserBuildSettings.iOSXcodeBuildConfig, XcodeBuildConfig.Release);
#endif
		if (failures.Count > 0)
		{
			throw new InvalidOperationException(
				"[iOSBuild] PlayerSettings verification failed (" + failures.Count + "): " + string.Join("; ", failures));
		}
		Debug.Log("[iOSBuild] Verified configured iOS PlayerSettings.");
	}

	// Pin iOS texture compression to ASTC (Unity-recommended for A8+ iOS devices)
	// instead of relying on a fresh ProjectSettings default. The PlayerSettings
	// methods and enum are internal in Unity 6000.x, so both are resolved through
	// reflection and a failure only logs a warning.
	private static void ConfigureIosTextureCompression()
	{
		try
		{
			const BindingFlags Flags = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
			MethodInfo setter = null;
			foreach (MethodInfo candidate in typeof(PlayerSettings).GetMethods(Flags))
			{
				if (candidate.Name != "SetDefaultTextureCompressionFormat")
					continue;
				ParameterInfo[] parameters = candidate.GetParameters();
				if (parameters.Length == 2
					&& parameters[0].ParameterType == typeof(BuildTarget)
					&& parameters[1].ParameterType.IsEnum)
				{
					setter = candidate;
					break;
				}
			}
			if (setter == null)
			{
				Debug.LogWarning("[iOSBuild] PlayerSettings.SetDefaultTextureCompressionFormat not found; keeping existing iOS texture compression default.");
				return;
			}
			object astc = Enum.Parse(setter.GetParameters()[1].ParameterType, "ASTC");
			setter.Invoke(null, new object[] { BuildTarget.iOS, astc });
			MethodInfo getter = null;
			foreach (MethodInfo candidate in typeof(PlayerSettings).GetMethods(Flags))
			{
				if (candidate.Name != "GetDefaultTextureCompressionFormat")
					continue;
				ParameterInfo[] parameters = candidate.GetParameters();
				if (parameters.Length == 1 && parameters[0].ParameterType == typeof(BuildTarget))
				{
					getter = candidate;
					break;
				}
			}
			object resolved = getter != null ? getter.Invoke(null, new object[] { BuildTarget.iOS }) : "ASTC";
			Debug.Log("[iOSBuild] iOS default texture compression format: " + resolved);
		}
		catch (Exception exception)
		{
			Debug.LogWarning("[iOSBuild] Could not set iOS default texture compression format to ASTC: " + exception.Message);
		}
	}

	private static string GetArgument(string name)
	{
		string[] arguments = Environment.GetCommandLineArgs();
		for (int i = 0; i < arguments.Length - 1; i++)
		{
			if (string.Equals(arguments[i], name, StringComparison.OrdinalIgnoreCase))
			{
				return arguments[i + 1];
			}
		}
		return null;
	}

	private static string Resolve(string argumentName, string environmentName, string fallback)
	{
		string value = GetArgument(argumentName);
		if (string.IsNullOrWhiteSpace(value))
		{
			value = Environment.GetEnvironmentVariable(environmentName);
		}
		return string.IsNullOrWhiteSpace(value) ? fallback : value.Trim();
	}

	private static void Exit(int code)
	{
		if (Application.isBatchMode)
		{
			EditorApplication.Exit(code);
		}
	}
}
