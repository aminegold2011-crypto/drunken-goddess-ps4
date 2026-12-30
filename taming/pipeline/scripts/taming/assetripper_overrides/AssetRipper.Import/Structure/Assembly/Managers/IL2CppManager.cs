using System.Collections.Concurrent;
using System.Reflection;
using AsmResolver.DotNet;
using AsmResolver.DotNet.Code.Cil;
using AsmResolver.PE.DotNet.Cil;
using AssetRipper.Import.Configuration;
using AssetRipper.Import.Logging;
using AssetRipper.Import.Structure.Platforms;
using Cpp2IL.Core.Api;
using Cpp2IL.Core.InstructionSets;
using Cpp2IL.Core.OutputFormats;
using Cpp2IL.Core.ProcessingLayers;
using LibCpp2IL;
using Cpp2IlApi = Cpp2IL.Core.Cpp2IlApi;

namespace AssetRipper.Import.Structure.Assembly.Managers;

public sealed class IL2CppManager : BaseManager
{
	/// <summary>
	/// Minimum Cpp2IL.Core version required for ScriptContentLevel.Level3 IL recovery.
	/// 1.0.11 contains the static-field/const, float, LEA, RGCTX, icall and metadata-init
	/// fixes (plus KFA logging in BuildAssemblies) that 1.0.9 lacks.
	/// </summary>
	public const string ExpectedCpp2IlVersion = "1.0.11";
	public const string ExpectedCpp2IlCommit = "9b2ca1a5a29acf20d1ac8581b887f643f64c9c58";
	private static readonly Version MinimumRecoveryVersion = new(1, 0, 11);

	static IL2CppManager()
	{
		InstructionSetRegistry.RegisterInstructionSet<X86InstructionSet>(DefaultInstructionSets.X86_32);
		InstructionSetRegistry.RegisterInstructionSet<X86InstructionSet>(DefaultInstructionSets.X86_64);
		InstructionSetRegistry.RegisterInstructionSet<WasmInstructionSet>(DefaultInstructionSets.WASM);
		InstructionSetRegistry.RegisterInstructionSet<ArmV7InstructionSet>(DefaultInstructionSets.ARM_V7);
		// Cpp2IL.Core 1.0.10+ removed the legacy Arm64InstructionSet type; the
		// NewArmV8InstructionSet implementation replaces it for ARMv8 binaries.
		InstructionSetRegistry.RegisterInstructionSet<NewArmV8InstructionSet>(DefaultInstructionSets.ARM_V8);

		LibCpp2IlBinaryRegistry.RegisterBuiltInBinarySupport();
	}

	public static List<Cpp2IlProcessingLayer> DefaultProcessingLayers { get; } =
	[
		new AttributeAnalysisProcessingLayer(),
		new MethodOverrideNameFixer(),
	];

	public static AsmResolverDllOutputFormatDefault DefaultOutputFormat { get; } = new();

	public static List<Cpp2IlProcessingLayer>? RecoveryProcessingLayers { get; set; }

	public static AsmResolverDllOutputFormat? RecoveryOutputFormat { get; set; }

	public static event Action? ClearStaticState;

	public string? GameAssemblyPath { get; private set; }
	public string? UnityPlayerPath { get; private set; }
	public string? GameDataPath { get; private set; }
	public string? MetaDataPath { get; private set; }
	public UnityVersion UnityVersion { get; private set; }
	/// <summary>
	/// For when analysis is reimplimented in Cpp2IL.
	/// </summary>
	private readonly ScriptContentLevel contentLevel;

	public IL2CppManager(Action<string> requestAssemblyCallback, ScriptContentLevel level) : base(requestAssemblyCallback)
	{
		contentLevel = level;
	}

	public override ScriptingBackend ScriptingBackend => ScriptingBackend.IL2Cpp;

	public override void Initialize(PlatformGameStructure gameStructure)
	{
		string? gameDataPath = gameStructure.GameDataPath;
		if (string.IsNullOrWhiteSpace(gameDataPath))
		{
			throw new ArgumentException($"{nameof(gameStructure.GameDataPath)} cannot be null or whitespace.", nameof(gameStructure));
		}

		GameDataPath = gameDataPath;
		GameAssemblyPath = gameStructure.Il2CppGameAssemblyPath;
		UnityPlayerPath = gameStructure.UnityPlayerPath;
		MetaDataPath = gameStructure.Il2CppMetaDataPath;

		UnityVersion = gameStructure.Version ?? Cpp2IlApi.DetermineUnityVersion(UnityPlayerPath, GameDataPath);

		if (UnityVersion == default)
		{
			throw new Exception("Could not determine the unity version");
		}
		else
		{
			Logger.Info(LogCategory.Import, $"During Il2Cpp initialization, found Unity version: {UnityVersion}");
		}

		LogCpp2IlVersion();

		Logger.SendStatusChange("loading_step_parse_il2cpp_metadata");

		ClearStaticState?.Invoke();

		Cpp2IlApi.InitializeLibCpp2Il(GameAssemblyPath!, MetaDataPath!, UnityVersion, false);

		Logger.SendStatusChange("loading_step_generate_dummy_dll");

		List<Cpp2IlProcessingLayer> processingLayers = contentLevel == ScriptContentLevel.Level3
			? RecoveryProcessingLayers ?? DefaultProcessingLayers
			: DefaultProcessingLayers;

		foreach (Cpp2IlProcessingLayer cpp2IlProcessingLayer in processingLayers)
		{
			cpp2IlProcessingLayer.PreProcess(Cpp2IlApi.CurrentAppContext, processingLayers);
		}

		foreach (Cpp2IlProcessingLayer cpp2IlProcessingLayer in processingLayers)
		{
			cpp2IlProcessingLayer.Process(Cpp2IlApi.CurrentAppContext);
		}

		AsmResolverDllOutputFormat outputFormat = contentLevel == ScriptContentLevel.Level3
			? RecoveryOutputFormat ?? DefaultOutputFormat
			: DefaultOutputFormat;

		if (contentLevel == ScriptContentLevel.Level3 && outputFormat is not AsmResolverDllOutputFormatIlRecovery)
		{
			throw new InvalidOperationException(
				$"ScriptContentLevel.Level3 requires AsmResolverDllOutputFormatIlRecovery, but configured output format is " +
				$"{outputFormat.GetType().Name} ({outputFormat.OutputFormatId}). Set IL2CppManager.RecoveryOutputFormat before Initialize().");
		}

		Logger.Info(LogCategory.Cpp2IL,
			$"Cpp2IL output format: {outputFormat.OutputFormatId} ({outputFormat.OutputFormatName}), scriptContentLevel={contentLevel}");

		// AssetRipper's Logger maps Cpp2IL WarningLog to LogType.Verbose, which is dropped
		// unless AllowVerbose is enabled. Capture Cpp2IL warnings/errors here so a skipped
		// method (DecompilerException) is still counted and surfaced in export.log.
		int warningCount = 0;
		int errorCount = 0;
		ConcurrentQueue<string> warningSamples = new();
		Cpp2IL.Core.Logging.Logger.LogEvent warningHandler = (message, _) =>
		{
			Interlocked.Increment(ref warningCount);
			if (warningSamples.Count < 20)
			{
				warningSamples.Enqueue(message.Trim());
			}
		};
		Cpp2IL.Core.Logging.Logger.LogEvent errorHandler = (message, _) =>
		{
			Interlocked.Increment(ref errorCount);
			_ = message;
		};
		Cpp2IL.Core.Logging.Logger.WarningLog += warningHandler;
		Cpp2IL.Core.Logging.Logger.ErrorLog += errorHandler;

		List<AssemblyDefinition> assemblies;
		try
		{
			assemblies = outputFormat.BuildAssemblies(Cpp2IlApi.CurrentAppContext);
		}
		finally
		{
			Cpp2IL.Core.Logging.Logger.WarningLog -= warningHandler;
			Cpp2IL.Core.Logging.Logger.ErrorLog -= errorHandler;
		}

		Logger.Info(LogCategory.Cpp2IL,
			$"Cpp2IL method decompile log: warnings={warningCount} errors={errorCount}");
		foreach (string sample in warningSamples)
		{
			Logger.Warning(LogCategory.Cpp2IL, $"Cpp2IL skipped method: {sample}");
		}

		if (contentLevel == ScriptContentLevel.Level3)
		{
			RecoveryDiagnosticSummary summary = ScanRecoveryDiagnostics(assemblies);
			Logger.Info(LogCategory.Cpp2IL, summary.Format());
		}

		foreach (AssemblyDefinition assembly in assemblies)
		{
			Add(assembly);
		}
	}

	~IL2CppManager()
	{
		Dispose(false);
	}

	public static string DescribeCpp2IlAssembly()
	{
		System.Reflection.Assembly assembly = typeof(Cpp2IlApi).Assembly;
		Version? version = assembly.GetName().Version;
		string informational = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? "(none)";
		return $"{assembly.GetName().Name} {version} informational={informational}";
	}

	private void LogCpp2IlVersion()
	{
		System.Reflection.Assembly assembly = typeof(Cpp2IlApi).Assembly;
		Version version = assembly.GetName().Version ?? new Version(0, 0);
		string informational = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? string.Empty;

		Logger.Info(LogCategory.Cpp2IL, $"Cpp2IL.Core assembly: {DescribeCpp2IlAssembly()}");

		if (contentLevel == ScriptContentLevel.Level3)
		{
			if (version < MinimumRecoveryVersion)
			{
				throw new InvalidOperationException(
					$"Cpp2IL.Core {version} is too old for IL recovery; need >= {ExpectedCpp2IlVersion} " +
					$"(pinned commit {ExpectedCpp2IlCommit}). Check the AssetRipper.Cpp2IL.Core PackageReference in AssetRipper.Import.csproj.");
			}

			if (!informational.Contains(ExpectedCpp2IlCommit, StringComparison.OrdinalIgnoreCase))
			{
				Logger.Warning(LogCategory.Cpp2IL,
					$"Cpp2IL.Core informational version '{informational}' does not reference pinned commit {ExpectedCpp2IlCommit}; " +
					"IL recovery output may differ from the CI pin.");
			}
		}
	}

	/// <summary>
	/// Counts Cpp2IL diagnostic string literals embedded in generated method bodies.
	/// Cpp2IL 1.0.9 and 1.0.11 both emit these via ldstr (1.0.9 calls Console.WriteLine,
	/// 1.0.11 calls Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue), so the count is a
	/// direct measure of how many IL-generation fallbacks remain in the recovered assemblies.
	/// </summary>
	public static RecoveryDiagnosticSummary ScanRecoveryDiagnostics(IEnumerable<AssemblyDefinition> assemblies)
	{
		RecoveryDiagnosticSummary summary = new();
		foreach (AssemblyDefinition assembly in assemblies)
		{
			summary.Assemblies++;
			foreach (ModuleDefinition module in assembly.Modules)
			{
				foreach (TypeDefinition type in module.GetAllTypes())
				{
					foreach (MethodDefinition method in type.Methods)
					{
						CilMethodBody? body;
						try
						{
							body = method.CilMethodBody;
						}
						catch
						{
							summary.MethodsWithInvalidBody++;
							continue;
						}

						if (body is null)
						{
							continue;
						}

						summary.Methods++;
						bool hasDiagnostic = false;
						foreach (CilInstruction instruction in body.Instructions)
						{
							if (instruction.OpCode != CilOpCodes.Ldstr || instruction.Operand is not string text)
							{
								continue;
							}

							DiagnosticKind kind = ClassifyDiagnostic(text);
							if (kind == DiagnosticKind.None)
							{
								continue;
							}

							summary.Increment(kind);
							hasDiagnostic = true;
						}

						if (hasDiagnostic)
						{
							summary.MethodsWithDiagnostics++;
						}
					}
				}
			}
		}

		return summary;
	}

	private static DiagnosticKind ClassifyDiagnostic(string text)
	{
		if (text.StartsWith("Unmanaged memory load: ", StringComparison.Ordinal))
		{
			return DiagnosticKind.UnmanagedMemoryLoad;
		}

		if (text.StartsWith("Method not found @", StringComparison.Ordinal))
		{
			return DiagnosticKind.MethodNotFound;
		}

		if (text.StartsWith("Indirect call: ", StringComparison.Ordinal) || text.StartsWith("Indirect jump: ", StringComparison.Ordinal))
		{
			return DiagnosticKind.IndirectCall;
		}

		if (text.StartsWith("Constructor not found for: ", StringComparison.Ordinal))
		{
			return DiagnosticKind.ConstructorNotFound;
		}

		if (text.StartsWith("Warning: ", StringComparison.Ordinal))
		{
			return DiagnosticKind.Warnings;
		}

		if (text.StartsWith("Unknown call target operand: ", StringComparison.Ordinal)
			|| text.StartsWith("Unknown operand: ", StringComparison.Ordinal)
			|| text.StartsWith("Unknown instruction: ", StringComparison.Ordinal)
			|| text.StartsWith("Invalid instruction: ", StringComparison.Ordinal)
			|| text.StartsWith("Not implemented instruction: ", StringComparison.Ordinal)
			|| text.StartsWith("Non static method called without 'this' param", StringComparison.Ordinal)
			|| text.StartsWith("Store into unknown operand: ", StringComparison.Ordinal)
			|| text.StartsWith("Phi opcodes should not exist", StringComparison.Ordinal))
		{
			return DiagnosticKind.Other;
		}

		return DiagnosticKind.None;
	}

	internal enum DiagnosticKind
	{
		None,
		UnmanagedMemoryLoad,
		MethodNotFound,
		IndirectCall,
		ConstructorNotFound,
		Warnings,
		Other,
	}

	public sealed class RecoveryDiagnosticSummary
	{
		public int Assemblies { get; internal set; }
		public int Methods { get; internal set; }
		public int MethodsWithDiagnostics { get; internal set; }
		public int MethodsWithInvalidBody { get; internal set; }
		public int UnmanagedMemoryLoad { get; private set; }
		public int MethodNotFound { get; private set; }
		public int IndirectCall { get; private set; }
		public int ConstructorNotFound { get; private set; }
		public int Warnings { get; private set; }
		public int Other { get; private set; }

		public int Total => UnmanagedMemoryLoad + MethodNotFound + IndirectCall + ConstructorNotFound + Warnings + Other;

		internal void Increment(DiagnosticKind kind)
		{
			switch (kind)
			{
				case DiagnosticKind.UnmanagedMemoryLoad:
					UnmanagedMemoryLoad++;
					break;
				case DiagnosticKind.MethodNotFound:
					MethodNotFound++;
					break;
				case DiagnosticKind.IndirectCall:
					IndirectCall++;
					break;
				case DiagnosticKind.ConstructorNotFound:
					ConstructorNotFound++;
					break;
				case DiagnosticKind.Warnings:
					Warnings++;
					break;
				case DiagnosticKind.Other:
					Other++;
					break;
			}
		}

		public string Format()
		{
			return $"Cpp2IL IL recovery diagnostics: assemblies={Assemblies} methods={Methods} methods_with_diagnostics={MethodsWithDiagnostics} " +
				$"methods_with_invalid_body={MethodsWithInvalidBody} unmanaged_memory_load={UnmanagedMemoryLoad} method_not_found={MethodNotFound} " +
				$"indirect_call={IndirectCall} constructor_not_found={ConstructorNotFound} warnings={Warnings} other={Other} total={Total}";
		}
	}
}
