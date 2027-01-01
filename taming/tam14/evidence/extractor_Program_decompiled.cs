using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using APIUpdater.Framework.Log;
using APIUpdater.Framework.Util;
using Mono.Cecil;

namespace ApiUpdater.MovedFromOptimizer;

internal class Program
{
	public static int Main(string[] args)
	{
		try
		{
			return RealMain(args);
		}
		catch (Exception ex)
		{
			Console.WriteLine(ex.ToString());
			return 1;
		}
	}

	public static int RealMain(string[] args)
	{
		if (args.Length < 2)
		{
			Console.WriteLine($"Invalid command line arguments. Expected  `path of output file` and `paths of assemblies to process` and. Got {args.Length} args.");
			return -1;
		}
		IAPIUpdaterListener logger = Utils.ConsoleListenerWithLogLevelFromEnvironmentVarFor("MovedFromOptimizer", LogLevel.Error);
		using StreamWriter outputFile = File.CreateText(args[0]);
		string[] array = args.Skip(1).SelectMany(Resolve).ToArray();
		foreach (string text in array)
		{
			if (text.EndsWith("dll"))
			{
				CollectMovedFromTypeNamesFromAssembly(text, outputFile, logger);
			}
			else
			{
				CollectMovedFromTypeNamesFromPreviouslyWrittenOutputFile(text, outputFile);
			}
		}
		return 0;
	}

	private static IEnumerable<string> Resolve(string arg)
	{
		if (!arg.StartsWith("@"))
		{
			yield return arg;
			yield break;
		}
		string[] array = File.ReadAllLines(arg.Substring(1));
		for (int i = 0; i < array.Length; i++)
		{
			yield return array[i];
		}
	}

	private static void CollectMovedFromTypeNamesFromPreviouslyWrittenOutputFile(string arg, StreamWriter outputFile)
	{
		string value = File.ReadAllText(arg);
		outputFile.Write(value);
	}

	private static void CollectMovedFromTypeNamesFromAssembly(string assemblyPath, StreamWriter outputFile, IAPIUpdaterListener logger)
	{
		logger.Log(LogLevel.Info, "Processing " + assemblyPath);
		Stopwatch stopwatch = Stopwatch.StartNew();
		using AssemblyDefinition assemblyDefinition = AssemblyDefinition.ReadAssembly(assemblyPath, new ReaderParameters(ReadingMode.Deferred));
		int num = 0;
		HashSet<string> hashSet = new HashSet<string>();
		foreach (TypeDefinition type in assemblyDefinition.MainModule.Types)
		{
			CustomAttribute customAttribute = type.CustomAttributes.SingleOrDefault((CustomAttribute ca) => ca.Constructor.FullName.Contains("UnityEngine.Scripting.APIUpdating.MovedFromAttribute"));
			if (customAttribute == null || !ShouldUpdate(customAttribute, type, out var sourceNamespace, out var sourceTypeName))
			{
				continue;
			}
			if (hashSet.Add(sourceTypeName))
			{
				outputFile.WriteLine(sourceTypeName);
			}
			string[] array = sourceNamespace.Split('.');
			foreach (string text in array)
			{
				if (hashSet.Add(text))
				{
					outputFile.WriteLine(text);
				}
			}
			num++;
		}
		stopwatch.Stop();
		logger.Log(LogLevel.Info, $"Found {num} types in {stopwatch.ElapsedMilliseconds}ms.");
	}

	private static bool ShouldUpdate(CustomAttribute movedFromAttr, TypeDefinition movedType, out string sourceNamespace, out string sourceTypeName)
	{
		sourceTypeName = movedType.AsUnqualifiedCSharpTypeReferenceName(includeTypeParameterNames: false);
		if (movedFromAttr.Constructor.Parameters.Count == 1)
		{
			sourceNamespace = (string)movedFromAttr.ConstructorArguments[0].Value;
			return true;
		}
		sourceNamespace = (string)movedFromAttr.ConstructorArguments[1].Value;
		return (bool)movedFromAttr.ConstructorArguments[0].Value;
	}
}
