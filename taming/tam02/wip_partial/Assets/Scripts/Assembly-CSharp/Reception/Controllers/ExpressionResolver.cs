using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;

namespace Reception.Controllers
{
	public static class ExpressionResolver
	{
		public static readonly ExpressionTokens[] SexRotationLow;

		public static readonly ExpressionTokens[] SexRotationMid;

		public static readonly ExpressionTokens[] SexRotationHigh;

		public static readonly ExpressionTokens[] MasturbationRotationExtra;

		public static SubmissionLevel GetSubmissionLevel(int obedienceLevel)
		{
			//IL_0018: Expected Obj, but got I
			//IL_002f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0034: Expected Obj, but got Unknown
			//IL_0073: Unknown result type (might be due to invalid IL or missing references)
			//IL_0078: Expected Obj, but got Unknown
			//IL_0081: Unknown result type (might be due to invalid IL or missing references)
			//IL_0086: Expected Obj, but got Unknown
			//IL_00f3: Expected Obj, but got I4
			//IL_00fc: Unknown result type (might be due to invalid IL or missing references)
			//IL_0101: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			nint num = default;
			object obj = num >> 1;
			object obj2 = obj >> 31;
			object obj3 = obj2 + 1;
			object obj4 = obj3 + obj;
			bool flag = (nint)obj4 <= 2;
			SubmissionLevel result = SubmissionLevel.Low;
			if (!flag)
			{
				object obj5 = obj4 - 4;
				object obj6 = obj4 ^ 4;
				object obj7 = obj4 ^ obj5;
				object obj8 = obj6 & obj7;
				bool flag2 = (nint)obj8 < 0;
				bool flag3 = (nint)obj5 < 0;
				bool flag4 = obj5 == null;
				bool flag5 = flag3 == flag2;
				bool flag6 = !flag4;
				object obj9 = flag6 & flag5;
				result = (SubmissionLevel)(obj9 + 1);
			}
			return result;
		}

		public static SubmissionLevel ConvertCategory(ObedienceCategory cat)
		{
			//IL_0034: Expected Obj, but got I4
			bool flag = cat == ObedienceCategory.Low;
			SubmissionLevel result = SubmissionLevel.Low;
			if (!flag)
			{
				object obj = cat - 1;
				bool flag2 = obj == null;
				bool flag3 = !flag2;
				result = (SubmissionLevel)((flag3 ? 1 : 0) + 1);
			}
			return result;
		}

		public static SubmissionLevel GetSubmissionLevelForGuestTouching(GameState state)
		{
			//IL_0095: Expected I4, but got Obj
			if (state != null)
			{
				ObedienceTier tier = state.GetTier();
				if (tier == ObedienceTier.Tier5)
				{
					return SubmissionLevel.Mid;
				}
				bool flag = tier != ObedienceTier.Tier6;
				SubmissionLevel result = SubmissionLevel.Low;
				if (!flag)
				{
					result = SubmissionLevel.High;
				}
				return result;
			}
			NullReferenceException ex = new NullReferenceException();
			return (SubmissionLevel)ex;
		}

		public static ArousalLevel GetArousalLevel(float arousal)
		{
			//IL_0062: Expected Obj, but got I4
			//IL_006b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0070: Expected I4, but got Unknown
			bool flag = 33f > arousal;
			ArousalLevel result = ArousalLevel.Low;
			if (!flag)
			{
				bool flag2 = 75f < arousal;
				float num = 75f - arousal;
				bool flag3 = num == 0f;
				object obj = flag2 | flag3;
				result = (ArousalLevel)(obj + 1);
			}
			return result;
		}

		public static OrgasmStage GetOrgasmStage(float orgasm)
		{
			//IL_009c: Expected Obj, but got I4
			//IL_00a5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00aa: Expected I4, but got Unknown
			if (30f < orgasm)
			{
				if (55f < orgasm)
				{
					if (85f < orgasm)
					{
						bool flag = 100f < orgasm;
						float num = 100f - orgasm;
						bool flag2 = num == 0f;
						object obj = flag | flag2;
						return (OrgasmStage)(obj + 3);
					}
					return OrgasmStage.High;
				}
				return OrgasmStage.Mid;
			}
			return OrgasmStage.Low;
		}

		public static int GetBlushLevel(float orgasm)
		{
			if (30f < orgasm)
			{
				if (55f < orgasm)
				{
					bool flag = 85f < orgasm;
					return (flag ? 1 : 0) + 2;
				}
				return 1;
			}
			return 0;
		}

		public unsafe static ExpressionTokens GetTokens_WorkFocus(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0136: Expected native int or pointer, but got VT
			//IL_0140: Expected native int or pointer, but got VT
			//IL_014a: Expected native int or pointer, but got VT
			//IL_0189: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AC5]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			switch (arousal)
			{
			default:
				switch (sub)
				{
				default:
					eye = "3-3";
					eyebrow = "1";
					break;
				case SubmissionLevel.Mid:
					eye = "3-1";
					eyebrow = "1";
					break;
				case SubmissionLevel.Low:
					eye = "3-1";
					eyebrow = "4";
					break;
				}
				break;
			case ArousalLevel.Mid:
				if (sub != SubmissionLevel.High)
				{
					eye = "3-1";
					eyebrow = "1";
				}
				else
				{
					eye = "3-3";
					eyebrow = "1";
				}
				break;
			case ArousalLevel.Low:
				eye = "1-1";
				eyebrow = "1";
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_OrderReceived(SubmissionLevel sub, ArousalLevel arousal, bool isWorkFocused)
		{
			//IL_0229: Expected native int or pointer, but got VT
			//IL_0233: Expected native int or pointer, but got VT
			//IL_023d: Expected native int or pointer, but got VT
			//IL_027b: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AC6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string head;
			string eye;
			string eyebrow;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					if (arousal != ArousalLevel.Low)
					{
						if (arousal != ArousalLevel.Mid)
						{
							if (isWorkFocused)
							{
								head = "Head2";
								eye = "2-1";
								eyebrow = "3";
							}
							else
							{
								head = "Head1";
								eye = "3-3";
								eyebrow = "1";
							}
							goto IL_025f;
						}
						if (isWorkFocused)
						{
							goto IL_0293;
						}
					}
					eyebrow = "1";
				}
				else
				{
					if (arousal != ArousalLevel.Low)
					{
						if (arousal != ArousalLevel.Mid)
						{
							if (isWorkFocused)
							{
								goto IL_0293;
							}
						}
						else if (isWorkFocused)
						{
							goto IL_0293;
						}
						head = "Head1";
						eye = "3-2";
						eyebrow = "5";
						goto IL_025f;
					}
					eyebrow = "5";
				}
				head = "Head1";
				eye = "1-2";
			}
			else
			{
				switch (arousal)
				{
				default:
					head = "Head1";
					eye = "3-2";
					eyebrow = "4";
					break;
				case ArousalLevel.Mid:
					head = "Head1";
					eye = "3-2";
					eyebrow = "2";
					break;
				case ArousalLevel.Low:
					head = "Head1";
					eye = "3-2";
					eyebrow = "2";
					break;
				}
			}
			goto IL_025f;
			IL_025f:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_0293:
			head = "Head2";
			eye = "2-1";
			eyebrow = "3";
			goto IL_025f;
		}

		public unsafe static ExpressionTokens GetTokens_ShamefulOrder(SubmissionLevel sub, Reaction reaction, int submissionStage)
		{
			//IL_004f: Expected Obj, but got I4
			//IL_0169: Expected native int or pointer, but got VT
			//IL_0173: Expected native int or pointer, but got VT
			//IL_017d: Expected native int or pointer, but got VT
			//IL_01c9: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AC7]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag;
			if (reaction == Reaction.Refused)
			{
				flag = true;
			}
			else
			{
				object obj = reaction - 1;
				bool flag2 = obj == null;
				flag = flag2;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			string eye;
			string head;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					if (submissionStage > 5)
					{
						eyebrow = "1";
						eye = "2-1";
						goto IL_019f;
					}
					head = "Head1";
					eyebrow = "5";
					eye = "3-3";
				}
				else if (!flag)
				{
					head = "Head1";
					eyebrow = "3";
					eye = "4";
				}
				else
				{
					head = "Head1";
					eyebrow = "4";
					eye = "Close";
				}
				goto IL_01ad;
			}
			eyebrow = "2";
			eye = "1-4";
			goto IL_019f;
			IL_01ad:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_019f:
			head = "Head2";
			goto IL_01ad;
		}

		public unsafe static ExpressionTokens GetTokens_ShamefulOrderStop(SubmissionLevel sub)
		{
			//IL_0088: Expected native int or pointer, but got VT
			//IL_0092: Expected native int or pointer, but got VT
			//IL_009c: Expected native int or pointer, but got VT
			//IL_00db: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AC8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			string eye;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					eyebrow = "1";
					eye = "3-1";
					goto IL_00be;
				}
				eyebrow = "5";
			}
			else
			{
				eyebrow = "2";
			}
			eye = "Close";
			goto IL_00be;
			IL_00be:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_ShamefulPose(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0102: Expected native int or pointer, but got VT
			//IL_010c: Expected native int or pointer, but got VT
			//IL_0116: Expected native int or pointer, but got VT
			//IL_0155: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AC9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			switch (sub)
			{
			default:
				if (arousal != ArousalLevel.High)
				{
					eye = "1-1";
					eyebrow = "1";
				}
				else
				{
					eye = "1-3";
					eyebrow = "1";
				}
				break;
			case SubmissionLevel.Mid:
				if (arousal != ArousalLevel.High)
				{
					eye = "3-1";
					eyebrow = "3";
				}
				else
				{
					eye = "3-3";
					eyebrow = "5";
				}
				break;
			case SubmissionLevel.Low:
				eye = "4";
				eyebrow = "2";
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_BodyTouched(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_01af: Expected native int or pointer, but got VT
			//IL_01b9: Expected native int or pointer, but got VT
			//IL_01c3: Expected native int or pointer, but got VT
			//IL_020f: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ACA]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string head;
			string eyebrow;
			string eye;
			ExpressionTokens expressionTokens2;
			if (sub != SubmissionLevel.Low)
			{
				if (sub == SubmissionLevel.Mid)
				{
					switch (arousal)
					{
					default:
						head = "Head1";
						eyebrow = "3";
						eye = "3-3";
						expressionTokens2 = expressionTokens;
						break;
					case ArousalLevel.Mid:
						head = "Head1";
						eyebrow = "4";
						eye = "1-1";
						expressionTokens2 = expressionTokens;
						break;
					case ArousalLevel.Low:
						head = "Head1";
						eyebrow = "3";
						eye = "1-1";
						expressionTokens2 = expressionTokens;
						break;
					}
					goto IL_01f3;
				}
				eyebrow = "1";
				eye = "1-1";
			}
			else
			{
				if (arousal != ArousalLevel.Low)
				{
					if (arousal != ArousalLevel.Mid)
					{
						head = "Head1";
						eyebrow = "2";
						eye = "3-3";
					}
					else
					{
						head = "Head1";
						eyebrow = "2";
						eye = "3-1";
					}
					goto IL_0219;
				}
				eyebrow = "2";
				eye = "3-1";
			}
			head = "Head1";
			goto IL_0219;
			IL_0219:
			expressionTokens2 = expressionTokens;
			goto IL_01f3;
			IL_01f3:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_EroZoneTouched(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_01bf: Expected native int or pointer, but got VT
			//IL_01c9: Expected native int or pointer, but got VT
			//IL_01d3: Expected native int or pointer, but got VT
			//IL_0228: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ACB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			string eye;
			string head;
			switch (sub)
			{
			default:
				switch (arousal)
				{
				default:
					eyebrow = "5";
					eye = "5-4";
					head = "Head1";
					break;
				case ArousalLevel.Mid:
					eyebrow = "1";
					eye = "4";
					head = "Head1";
					break;
				case ArousalLevel.Low:
					eyebrow = "1";
					eye = "3-3";
					head = "Head1";
					break;
				}
				break;
			case SubmissionLevel.Mid:
				if (arousal != ArousalLevel.Low)
				{
					bool flag = arousal == ArousalLevel.Mid;
					eye = "2-2";
					if (!flag)
					{
						eyebrow = "4";
						eye = "2-2";
						head = "Head2";
						break;
					}
				}
				else
				{
					eye = "2-3";
				}
				eyebrow = "3";
				head = "Head2";
				break;
			case SubmissionLevel.Low:
				if (arousal != ArousalLevel.Low && arousal != ArousalLevel.Mid)
				{
					eyebrow = "2";
					eye = "2-3";
					head = "Head2";
				}
				else
				{
					eyebrow = "2";
					eye = "2-5";
					head = "Head2";
				}
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_EroZoneTormented(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_01c6: Expected native int or pointer, but got VT
			//IL_01d0: Expected native int or pointer, but got VT
			//IL_01da: Expected native int or pointer, but got VT
			//IL_0234: Expected native int or pointer, but got VT
			//IL_0116: Expected native int or pointer, but got VT
			//IL_0120: Expected native int or pointer, but got VT
			//IL_012a: Expected native int or pointer, but got VT
			//IL_00a5: Expected native int or pointer, but got VT
			//IL_00b7: Expected native int or pointer, but got VT
			//IL_00c9: Expected native int or pointer, but got VT
			//IL_0191: Expected native int or pointer, but got VT
			//IL_019b: Expected native int or pointer, but got VT
			//IL_01a5: Expected native int or pointer, but got VT
			//IL_00d8: Expected native int or pointer, but got VT
			//IL_00e2: Expected native int or pointer, but got VT
			//IL_00ec: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ACC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			string eye;
			string eyebrow;
			string head;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					if (arousal != ArousalLevel.Low)
					{
						if (arousal != ArousalLevel.Mid)
						{
							goto IL_008a;
						}
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
						eye = "4";
						eyebrow = "5";
						head = "Head1";
					}
					else
					{
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
						eye = "5-3";
						eyebrow = "1";
						head = "Head1";
					}
					goto IL_0218;
				}
				if (arousal != ArousalLevel.Low)
				{
					if (arousal != ArousalLevel.Mid)
					{
						goto IL_008a;
					}
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
					eye = "1-4";
					eyebrow = "1";
					goto IL_023e;
				}
			}
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			eye = "1-5";
			eyebrow = "1";
			goto IL_023e;
			IL_008a:
			ExpressionTokens expressionTokens2 = ExpressionTokens.HeadOnly("Head3");
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, expressionTokens2.head);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, expressionTokens2.eye);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, expressionTokens2.blush);
			goto IL_01f6;
			IL_01f6:
			return expressionTokens;
			IL_023e:
			head = "Head2";
			goto IL_0218;
			IL_0218:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			goto IL_01f6;
		}

		public unsafe static ExpressionTokens GetTokens_Inserted(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0153: Expected native int or pointer, but got VT
			//IL_015d: Expected native int or pointer, but got VT
			//IL_0167: Expected native int or pointer, but got VT
			//IL_01b4: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ACD]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			string eye;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					switch (arousal)
					{
					default:
						eyebrow = "2";
						eye = "3-3";
						break;
					case ArousalLevel.Mid:
						eyebrow = "1";
						eye = "3-2";
						break;
					case ArousalLevel.Low:
						eyebrow = "1";
						eye = "1-2";
						break;
					}
				}
				else
				{
					bool flag = arousal == ArousalLevel.Low;
					eyebrow = "3";
					if (flag)
					{
						goto IL_0189;
					}
					if (arousal != ArousalLevel.Mid)
					{
						eyebrow = "3";
						eye = "3-3";
					}
					else
					{
						eyebrow = "3";
						eye = "3-2";
					}
				}
				goto IL_0197;
			}
			eyebrow = "3";
			goto IL_0189;
			IL_0197:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_0189:
			eye = "5-2";
			goto IL_0197;
		}

		public unsafe static ExpressionTokens GetTokens_Removed(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0153: Expected native int or pointer, but got VT
			//IL_015d: Expected native int or pointer, but got VT
			//IL_0167: Expected native int or pointer, but got VT
			//IL_01a6: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ACE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			if (sub != SubmissionLevel.Low && sub != SubmissionLevel.Mid)
			{
				switch (arousal)
				{
				default:
					eye = "3-2";
					eyebrow = "5";
					break;
				case ArousalLevel.Mid:
					eye = "1-2";
					eyebrow = "5";
					break;
				case ArousalLevel.Low:
					eye = "3-2";
					eyebrow = "1";
					break;
				}
			}
			else
			{
				switch (arousal)
				{
				default:
					eye = "1-2";
					eyebrow = "5";
					break;
				case ArousalLevel.Mid:
					eye = "Close";
					eyebrow = "3";
					break;
				case ArousalLevel.Low:
					eye = "Close";
					eyebrow = "3";
					break;
				}
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens? GetTokens_TouchRefusal(ExpressionCategory cat, SubmissionLevel sub)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_00bd: Expected VT, but got I4
			//IL_00cb: Expected VT, but got Ref
			//IL_00fb: Expected native int or pointer, but got VT
			//IL_010e: Expected VT, but got Ref
			//IL_011c: Expected VT, but got Ref
			//IL_0163: Expected native int or pointer, but got VT
			object obj2 = default;
			object obj = (object)(&obj2);
			IntPtr intPtr = default;
			if (intPtr != (IntPtr)0)
			{
				goto IL_0066;
			}
			string eye;
			if (sub != (SubmissionLevel)12)
			{
				if (sub != (SubmissionLevel)15)
				{
					goto IL_0066;
				}
				eye = "2-5";
			}
			else
			{
				eye = "1-5";
			}
			ExpressionTokens expressionTokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 17));
			_ = 0;
			_ = 0;
			_ = 0;
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head2", "2", eye, mouth, blush, despise));
			ExpressionTokens value = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 39));
			ExpressionTokens? expressionTokens2 = (ExpressionTokens?)(object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-1]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-11]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+F]");
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens?(value));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-49]");
			((ExpressionCategory*)(int)cat)->value__ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-39]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-29]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-19]");
			_ = 0;
			goto IL_00b8;
			IL_00b8:
			return (ExpressionTokens?)(object)cat;
			IL_0066:
			((ExpressionCategory*)(int)cat)->value__ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-19]");
			_ = 0;
			goto IL_00b8;
		}

		public unsafe static ExpressionTokens GetTokens_UndressedHidden(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_01d2: Expected native int or pointer, but got VT
			//IL_01dc: Expected native int or pointer, but got VT
			//IL_01e6: Expected native int or pointer, but got VT
			//IL_0225: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD0]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			switch (sub)
			{
			default:
				switch (arousal)
				{
				default:
					eye = "2-1";
					eyebrow = "3";
					break;
				case ArousalLevel.Mid:
					eye = "2-3";
					eyebrow = "3";
					break;
				case ArousalLevel.Low:
					eye = "2-3";
					eyebrow = "1";
					break;
				}
				break;
			case SubmissionLevel.Mid:
				switch (arousal)
				{
				default:
					eye = "2-3";
					eyebrow = "3";
					break;
				case ArousalLevel.Mid:
					eye = "1-3";
					eyebrow = "1";
					break;
				case ArousalLevel.Low:
					eye = "1-3";
					eyebrow = "1";
					break;
				}
				break;
			case SubmissionLevel.Low:
				switch (arousal)
				{
				default:
					eye = "2-3";
					eyebrow = "1";
					break;
				case ArousalLevel.Mid:
					eye = "2-3";
					eyebrow = "2";
					break;
				case ArousalLevel.Low:
					eye = "1-3";
					eyebrow = "2";
					break;
				}
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head2", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_UndressedVisible(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0158: Expected native int or pointer, but got VT
			//IL_0162: Expected native int or pointer, but got VT
			//IL_016c: Expected native int or pointer, but got VT
			//IL_01ab: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			if (sub != SubmissionLevel.Low)
			{
				if (sub != SubmissionLevel.Mid)
				{
					switch (arousal)
					{
					default:
						eye = "2-1";
						eyebrow = "3";
						break;
					case ArousalLevel.Mid:
						eye = "1-1";
						eyebrow = "3";
						break;
					case ArousalLevel.Low:
						eye = "1-2";
						eyebrow = "3";
						break;
					}
				}
				else
				{
					if (arousal == ArousalLevel.Low)
					{
						eyebrow = "1";
						goto IL_01b5;
					}
					if (arousal != ArousalLevel.Mid)
					{
						eye = "2-3";
						eyebrow = "1";
					}
					else
					{
						eye = "1-2";
						eyebrow = "1";
					}
				}
				goto IL_018e;
			}
			eyebrow = "2";
			goto IL_01b5;
			IL_018e:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head2", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_01b5:
			eye = "1-4";
			goto IL_018e;
		}

		public unsafe static ExpressionCategory? GetOutfitExpressionCategory(bool topOff, int botStage, DanaPose pose, bool topChanged, bool botChanged)
		{
			//IL_00f7: Expected Obj, but got I4
			//IL_0111: Expected Obj, but got I4
			//IL_016e: Expected VT, but got I4
			//IL_0177: Expected VT, but got Ref
			//IL_0020: Expected VT, but got I4
			//IL_0184: Expected native int or pointer, but got VT
			//IL_0128: Invalid comparison between VT and I4
			//IL_00c5: Expected VT, but got I4
			//IL_00d7: Expected VT, but got Ref
			//IL_0056: Expected VT, but got I4
			//IL_00a5: Expected VT, but got I4
			//IL_00b7: Expected VT, but got Ref
			//IL_0148: Invalid comparison between VT and I4
			//IL_0157: Expected VT, but got I4
			object obj = topChanged & topOff;
			bool flag = obj == null;
			object obj2 = !flag;
			ExpressionCategory? expressionCategory3;
			ExpressionCategory value;
			ExpressionCategory? expressionCategory4;
			ExpressionCategory? result;
			if (obj2 == null)
			{
				bool flag2 = botStage != 0;
				ExpressionCategory? expressionCategory = (ExpressionCategory?)(object)0;
				ExpressionCategory? expressionCategory2 = default;
				if (!flag2)
				{
					expressionCategory = expressionCategory2;
				}
				if (expressionCategory != (object)0)
				{
					if (pose != DanaPose.C)
					{
						expressionCategory3 = (ExpressionCategory?)(object)0;
						value = ExpressionCategory.UndressedHidden;
						expressionCategory4 = (ExpressionCategory?)(object)(&expressionCategory3);
					}
					else
					{
						expressionCategory3 = (ExpressionCategory?)(object)0;
						value = ExpressionCategory.UndressedVisible;
						expressionCategory4 = (ExpressionCategory?)(object)(&expressionCategory3);
					}
					goto IL_017c;
				}
				bool flag3 = botStage != 1;
				ExpressionCategory? expressionCategory5 = (ExpressionCategory?)(object)0;
				if (!flag3)
				{
					expressionCategory5 = expressionCategory2;
				}
				bool flag4 = expressionCategory5 == (object)0;
				result = (ExpressionCategory?)(object)0;
				if (flag4)
				{
					goto IL_0196;
				}
				value = ExpressionCategory.UndressedHidden;
			}
			else
			{
				value = ExpressionCategory.UndressedVisible;
			}
			expressionCategory3 = (ExpressionCategory?)(object)0;
			expressionCategory4 = (ExpressionCategory?)(object)(&expressionCategory3);
			goto IL_017c;
			IL_017c:
			*(ExpressionCategory?*)(nint)expressionCategory4 = value;
			result = expressionCategory3;
			goto IL_0196;
			IL_0196:
			return result;
		}

		public unsafe static ExpressionTokens? GetTokens_OutfitExposed(OutfitState outfit, int stage, float arousal)
		{
			//IL_0018: Unknown result type (might be due to invalid IL or missing references)
			//IL_001d: Expected Obj, but got Unknown
			//IL_0093: Invalid comparison between Obj and F4
			//IL_00a7: Expected Obj, but got I4
			//IL_00d4: Expected VT, but got I4
			//IL_0034: Expected Obj, but got I8
			//IL_004e: Expected Obj, but got I8
			object obj2 = default;
			object obj = obj2 - 87;
			object obj3 = default;
			bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)50f);
			object obj4 = stage - 1;
			bool flag2 = !flag;
			if ((nint)obj4 <= 5)
			{
				object obj5 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ r8_v1+46FA68+v48 @ rax_v3*4]");
				object obj6 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v68 @ rcx_v3 (should have been resolved before IL gen)");
			}
			((OutfitState*)(int)outfit)->value__ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rbp_v1-11]");
			_ = 0;
			return (ExpressionTokens?)(object)outfit;
		}

		public unsafe static ExpressionTokens GetTokens_WorkDisturbed()
		{
			//IL_004e: Expected native int or pointer, but got VT
			//IL_0060: Expected native int or pointer, but got VT
			//IL_0072: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD4]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = ExpressionTokens.HeadOnly("Head3");
			ExpressionTokens expressionTokens2 = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, expressionTokens.head);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, expressionTokens.eye);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, expressionTokens.blush);
			return expressionTokens2;
		}

		public unsafe static ExpressionTokens GetTokens_GuestService(GuestServiceContext context, SubmissionLevel sub, OrgasmStage orgasm = OrgasmStage.Low, bool isCovering = false, bool isDanaWiggling = false, int obedienceLevel = 1)
		{
			//IL_01b2: Expected native int or pointer, but got VT
			//IL_01bc: Expected native int or pointer, but got VT
			//IL_01c6: Expected native int or pointer, but got VT
			//IL_0189: Expected Obj, but got I8
			//IL_01a3: Expected Obj, but got I8
			//IL_005e: Expected native int or pointer, but got VT
			//IL_0068: Expected native int or pointer, but got VT
			//IL_0072: Expected native int or pointer, but got VT
			//IL_0216: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD5]");
			if ((nint)0 == 0)
			{
				_ = 1;
				object obj = "5";
			}
			object obj2 = default;
			ExpressionTokens expressionTokens = default;
			string eyebrow;
			string eye;
			string head;
			ExpressionTokens expressionTokens2;
			if (obj2 != null)
			{
				if (context != GuestServiceContext.GuestTouching)
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
					object obj3 = default;
					if ((nint)obj3 > 15)
					{
						if ((nint)obj3 > 20)
						{
							if ((nint)obj3 <= 25)
							{
								eyebrow = "3";
								eye = "3-3";
								head = "Head1";
								expressionTokens2 = expressionTokens;
								goto IL_01fa;
							}
							eyebrow = "5";
							eye = "3-3";
							head = "Head1";
						}
						else
						{
							eyebrow = "3";
							eye = "3-3";
							head = "Head1";
						}
					}
					else
					{
						eyebrow = "3";
						eye = "4";
						head = "Head1";
					}
					goto IL_01ed;
				}
			}
			else if (context > GuestServiceContext.GuestTouching)
			{
				goto IL_01ad;
			}
			object obj4 = 6442450944L;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdx_v3+46EEE4+context @ rdx (Reception.Data.GuestServiceContext)*4]");
			object obj5 = 0 + 6442450944L;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v107 @ rcx_v5 (should have been resolved before IL gen)");
			goto IL_01ad;
			IL_01ad:
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			eyebrow = "1";
			eye = "1-1";
			head = "Head1";
			goto IL_01ed;
			IL_01ed:
			expressionTokens2 = expressionTokens;
			goto IL_01fa;
			IL_01fa:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_GuestServiceMasturbation(int obedienceLevel, float arousalValue, float orgasmValue, bool toggle)
		{
			//IL_001d: Expected Obj, but got I4
			//IL_012e: Expected Obj, but got I4
			//IL_0067: Expected Obj, but got I4
			//IL_0070: Unknown result type (might be due to invalid IL or missing references)
			//IL_0075: Expected Obj, but got Unknown
			//IL_03dd: Expected native int or pointer, but got VT
			//IL_03e7: Expected native int or pointer, but got VT
			//IL_03f1: Expected native int or pointer, but got VT
			//IL_0120: Expected Obj, but got I4
			//IL_0112: Expected Obj, but got I4
			//IL_00f6: Expected Obj, but got I4
			//IL_00ff: Unknown result type (might be due to invalid IL or missing references)
			//IL_0104: Expected Obj, but got Unknown
			//IL_044d: Expected native int or pointer, but got VT
			bool flag = 33f > arousalValue;
			object obj = 0;
			if (!flag)
			{
				bool flag2 = 75f < arousalValue;
				float num = 75f - arousalValue;
				bool flag3 = num == 0f;
				object obj2 = flag2 | flag3;
				obj = obj2 + 1;
			}
			object obj4;
			if (30f < orgasmValue)
			{
				if (55f < orgasmValue)
				{
					if (85f < orgasmValue)
					{
						bool flag4 = 100f < orgasmValue;
						float num2 = 100f - orgasmValue;
						bool flag5 = num2 == 0f;
						object obj3 = flag4 | flag5;
						obj4 = obj3 + 3;
					}
					else
					{
						obj4 = 2;
					}
				}
				else
				{
					obj4 = 1;
				}
			}
			else
			{
				obj4 = 0;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			object obj5 = default;
			string eye;
			string head;
			ExpressionTokens expressionTokens2;
			if (obedienceLevel < 30)
			{
				if ((nint)obj4 != 3)
				{
					if (obj == null)
					{
						eyebrow = "2";
						goto IL_0416;
					}
					if ((nint)obj == 1)
					{
						if (obj5 == null)
						{
							eye = "4";
							eyebrow = "3";
							head = "Head1";
							expressionTokens2 = expressionTokens;
							goto IL_0431;
						}
						eye = "5-1";
						eyebrow = "5";
						head = "Head1";
					}
					else if (obj5 != null)
					{
						eye = "5-4";
						eyebrow = "1";
						head = "Head1";
					}
					else
					{
						eye = "5-1";
						eyebrow = "3";
						head = "Head1";
					}
					goto IL_0424;
				}
				eye = "5-5";
				eyebrow = "4";
			}
			else
			{
				if ((nint)obj4 == 3)
				{
					eyebrow = "1";
					goto IL_0416;
				}
				if (obj != null)
				{
					if ((nint)obj == 1)
					{
						if (obj5 != null)
						{
							eye = "5-4";
							eyebrow = "3";
							head = "Head1";
						}
						else
						{
							eye = "4";
							eyebrow = "3";
							head = "Head1";
						}
					}
					else if (obj5 != null)
					{
						eye = "5-4";
						eyebrow = "1";
						head = "Head1";
					}
					else
					{
						eye = "5-4";
						eyebrow = "1";
						head = "Head1";
					}
					goto IL_0424;
				}
				eye = "5-1";
				eyebrow = "5";
			}
			goto IL_0457;
			IL_0431:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_0416:
			eye = "4";
			goto IL_0457;
			IL_0424:
			expressionTokens2 = expressionTokens;
			goto IL_0431;
			IL_0457:
			head = "Head1";
			goto IL_0424;
		}

		public unsafe static ExpressionTokens? GetTokens_Detected(SubmissionLevel sub)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_007d: Expected VT, but got Ref
			//IL_00c9: Expected native int or pointer, but got VT
			//IL_00dc: Expected VT, but got Ref
			//IL_0135: Expected VT, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			ExpressionTokens expressionTokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 9));
			_ = 0;
			_ = 0;
			_ = 0;
			IntPtr intPtr = default;
			string eyebrow;
			string eye;
			switch ((long)intPtr)
			{
			default:
				eyebrow = "1";
				eye = "3-1";
				break;
			case 1L:
				eyebrow = "3";
				eye = "4";
				break;
			case 0L:
				eyebrow = "2";
				eye = "2-1";
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			ExpressionTokens value = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 39));
			((SubmissionLevel*)(int)sub)->value__ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+7]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-9]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+17]");
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(int)sub, new ExpressionTokens?(value));
			return (ExpressionTokens?)(object)sub;
		}

		public unsafe static ExpressionTokens GetTokens_PlayerMasturbatingBehind(SubmissionLevel sub)
		{
			//IL_009a: Expected native int or pointer, but got VT
			//IL_00a4: Expected native int or pointer, but got VT
			//IL_00ae: Expected native int or pointer, but got VT
			//IL_00ed: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			switch (sub)
			{
			default:
				eye = "1-2";
				eyebrow = "1";
				break;
			case SubmissionLevel.Mid:
				eye = "3-2";
				eyebrow = "1";
				break;
			case SubmissionLevel.Low:
				eye = "5-2";
				eyebrow = "2";
				break;
			}
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_SpermSplashed(SubmissionLevel sub)
		{
			//IL_00ac: Expected native int or pointer, but got VT
			//IL_00b6: Expected native int or pointer, but got VT
			//IL_00c0: Expected native int or pointer, but got VT
			//IL_00ff: Expected native int or pointer, but got VT
			//IL_0086: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eyebrow;
			string eye;
			string mouth = default;
			string blush = default;
			string despise = default;
			switch (sub)
			{
			default:
				eyebrow = "1";
				eye = "5-2";
				break;
			case SubmissionLevel.Mid:
				System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", "3", "5-1", mouth, blush, despise));
				return expressionTokens;
			case SubmissionLevel.Low:
				eyebrow = "2";
				eye = "2-1";
				break;
			}
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		public unsafe static ExpressionTokens GetTokens_SpermSplashed_B2(int stage, float arousal, float orgasm)
		{
			//IL_0372: Expected Obj, but got I4
			//IL_037a: Unknown result type (might be due to invalid IL or missing references)
			//IL_037f: Expected Obj, but got Unknown
			//IL_0399: Expected Obj, but got I4
			//IL_043d: Expected native int or pointer, but got VT
			//IL_0447: Expected native int or pointer, but got VT
			//IL_0451: Expected native int or pointer, but got VT
			//IL_0221: Expected Obj, but got I4
			//IL_0229: Unknown result type (might be due to invalid IL or missing references)
			//IL_022e: Expected Obj, but got Unknown
			//IL_0248: Expected Obj, but got I4
			//IL_052c: Expected native int or pointer, but got VT
			//IL_0408: Expected native int or pointer, but got VT
			//IL_0412: Expected native int or pointer, but got VT
			//IL_041c: Expected native int or pointer, but got VT
			//IL_0334: Expected native int or pointer, but got VT
			//IL_033e: Expected native int or pointer, but got VT
			//IL_0348: Expected native int or pointer, but got VT
			//IL_02e3: Expected native int or pointer, but got VT
			//IL_02ed: Expected native int or pointer, but got VT
			//IL_02f7: Expected native int or pointer, but got VT
			//IL_00d0: Expected Obj, but got I4
			//IL_00d8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00dd: Expected Obj, but got Unknown
			//IL_00f7: Expected Obj, but got I4
			//IL_02b7: Expected native int or pointer, but got VT
			//IL_02c1: Expected native int or pointer, but got VT
			//IL_02cb: Expected native int or pointer, but got VT
			//IL_01e3: Expected native int or pointer, but got VT
			//IL_01ed: Expected native int or pointer, but got VT
			//IL_01f7: Expected native int or pointer, but got VT
			//IL_0192: Expected native int or pointer, but got VT
			//IL_019c: Expected native int or pointer, but got VT
			//IL_01a6: Expected native int or pointer, but got VT
			//IL_03d3: Expected native int or pointer, but got VT
			//IL_03dd: Expected native int or pointer, but got VT
			//IL_03e7: Expected native int or pointer, but got VT
			//IL_04e3: Expected native int or pointer, but got VT
			//IL_04ed: Expected native int or pointer, but got VT
			//IL_04f7: Expected native int or pointer, but got VT
			//IL_015d: Expected native int or pointer, but got VT
			//IL_0167: Expected native int or pointer, but got VT
			//IL_0171: Expected native int or pointer, but got VT
			//IL_009b: Expected native int or pointer, but got VT
			//IL_00a5: Expected native int or pointer, but got VT
			//IL_00af: Expected native int or pointer, but got VT
			//IL_0282: Expected native int or pointer, but got VT
			//IL_028c: Expected native int or pointer, but got VT
			//IL_0296: Expected native int or pointer, but got VT
			//IL_0131: Expected native int or pointer, but got VT
			//IL_013b: Expected native int or pointer, but got VT
			//IL_0145: Expected native int or pointer, but got VT
			bool flag = arousal < 50f;
			bool flag2 = !flag;
			bool flag3 = orgasm < 70f;
			bool flag4 = !flag3;
			string mouth = default;
			string blush = default;
			string despise = default;
			ExpressionTokens expressionTokens2 = default;
			string eyebrow;
			string eye;
			if (stage != 4)
			{
				if (stage != 5)
				{
					if (stage < 6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD9]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						ExpressionTokens expressionTokens = new ExpressionTokens("Head1", "2", "2-1", mouth, blush, despise);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						goto IL_0464;
					}
					if (!flag2 && !flag4)
					{
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						eyebrow = "1";
						goto IL_0501;
					}
					object obj = (flag2 ? 1 : 0) ^ 1;
					object obj2 = flag4 & obj;
					bool flag5 = obj2 == null;
					object obj3 = !flag5;
					if (obj3 == null)
					{
						if (flag2 && !flag4)
						{
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
							eyebrow = "1";
							goto IL_0501;
						}
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						eye = "6-3";
						eyebrow = "2";
					}
					else
					{
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						eye = "6-2";
						eyebrow = "1";
					}
				}
				else if (!flag2 && !flag4)
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
					eye = "4-4";
					eyebrow = "1";
				}
				else
				{
					object obj4 = (flag2 ? 1 : 0) ^ 1;
					object obj5 = flag4 & obj4;
					bool flag6 = obj5 == null;
					object obj6 = !flag6;
					if (obj6 == null)
					{
						if (!flag2 || flag4)
						{
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
							eyebrow = "2";
							goto IL_0501;
						}
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						eye = "5-2";
						eyebrow = "1";
					}
					else
					{
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
						System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
						eye = "5-2";
						eyebrow = "1";
					}
				}
			}
			else if (!flag2 && !flag4)
			{
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
				eye = "4-4";
				eyebrow = "3";
			}
			else
			{
				object obj7 = (flag2 ? 1 : 0) ^ 1;
				object obj8 = flag4 & obj7;
				bool flag7 = obj8 == null;
				object obj9 = !flag7;
				if (obj9 != null)
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
					eyebrow = "4";
					goto IL_0501;
				}
				if (flag2 && !flag4)
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
					eye = "5-1";
					eyebrow = "4";
				}
				else
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens2)->blush, null);
					eye = "5-2";
					eyebrow = "4";
				}
			}
			goto IL_050f;
			IL_050f:
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			goto IL_0464;
			IL_0501:
			eye = "6-1";
			goto IL_050f;
			IL_0464:
			return expressionTokens2;
		}

		public static ExpressionCategory? GetTouchExpressionCategory(string touchCommandId)
		{
			//IL_00db: Expected VT, but got I4
			//IL_0652: Expected VT, but got I4
			//IL_06b1: Expected VT, but got I4
			//IL_0710: Expected VT, but got I4
			//IL_05c5: Expected VT, but got I4
			//IL_0566: Expected VT, but got I4
			//IL_04de: Expected VT, but got I4
			//IL_02cd: Expected VT, but got I4
			//IL_0512: Expected VT, but got I4
			//IL_0145: Expected VT, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
			object obj = default;
			string text;
			string text2;
			string text3;
			string text4;
			string text5;
			if ((long)obj > 2526987215L)
			{
				if ((long)obj <= 3184893988L)
				{
					if ((long)obj > 2900039271L)
					{
						if ((long)obj == 3082622116L)
						{
							text = "touch.pussy_caress";
						}
						else
						{
							if ((long)obj != 3176877415L)
							{
								if ((long)obj != 3184893988L)
								{
									goto IL_00d5;
								}
								text2 = "touch.dildo_torment";
								goto IL_079b;
							}
							text = "touch.nipple_play";
						}
					}
					else if ((long)obj == 2707271627L)
					{
						text = "touch.spank";
					}
					else
					{
						if ((long)obj != 2837555683L)
						{
							if ((long)obj != 2900039271L)
							{
								goto IL_00d5;
							}
							text3 = "touch.neck_lick";
							goto IL_077c;
						}
						text = "touch.finger_in";
					}
					goto IL_075d;
				}
				if ((long)obj <= 3787847523L)
				{
					if ((long)obj == 3425718300L)
					{
						text3 = "touch.boobs_grab";
					}
					else if ((long)obj == 3556328093L)
					{
						text3 = "touch.boobs_caress";
					}
					else
					{
						if ((long)obj != 3787847523L)
						{
							goto IL_00d5;
						}
						text3 = "touch.dick_back";
					}
					goto IL_077c;
				}
				if ((long)obj > 3866710902L)
				{
					if ((long)obj == 4116132144L)
					{
						text4 = "touch.finger_out";
						goto IL_073e;
					}
					if ((long)obj == 4146789223L)
					{
						text3 = "touch.ass_caress";
						goto IL_077c;
					}
				}
				else
				{
					if ((long)obj == 3850182086L)
					{
						text = "touch.pussy_lick";
						goto IL_075d;
					}
					if ((long)obj == 3866710902L)
					{
						text2 = "touch.finger_tickle";
						goto IL_079b;
					}
				}
			}
			else if ((nint)obj > 638648131)
			{
				if ((nint)obj > 919547676)
				{
					if ((nint)obj > 1820644445)
					{
						if ((long)obj == 2388831614L)
						{
							text5 = "touch.sex";
							goto IL_07ba;
						}
						if ((long)obj != 2526987215L)
						{
							goto IL_00d5;
						}
						text4 = "touch.dildo_stop";
					}
					else
					{
						if ((nint)obj != 1337015075)
						{
							if ((nint)obj != 1820644445)
							{
								goto IL_00d5;
							}
							text2 = "touch.finger_torment";
							goto IL_079b;
						}
						text4 = "touch.vibe_stop";
					}
					goto IL_073e;
				}
				if ((nint)obj == 772390245)
				{
					text = "touch.face_in_ass";
					goto IL_075d;
				}
				if ((nint)obj == 850195808)
				{
					if (touchCommandId == "touch.vibe_torment")
					{
						goto IL_04ca;
					}
				}
				else if ((nint)obj == 919547676)
				{
					text5 = "touch.dildo_in";
					goto IL_07ba;
				}
			}
			else if ((nint)obj > 294356818)
			{
				if ((nint)obj == 409124841)
				{
					text4 = "touch.dildo_out";
					goto IL_073e;
				}
				if ((nint)obj == 430957990)
				{
					if (touchCommandId == "touch.vibe_attach")
					{
						goto IL_05b1;
					}
				}
				else if ((nint)obj == 638648131)
				{
					text = "touch.smell_ass";
					goto IL_075d;
				}
			}
			else if ((nint)obj == 92499174)
			{
				if (touchCommandId == "touch.pussy_caress_c")
				{
					goto IL_063e;
				}
			}
			else if ((nint)obj == 235665911)
			{
				if (touchCommandId == "touch.vibe_remove")
				{
					goto IL_069d;
				}
			}
			else if ((nint)obj == 294356818 && touchCommandId == "touch.ass_grab")
			{
				goto IL_06fc;
			}
			goto IL_00d5;
			IL_069d:
			ExpressionCategory? expressionCategory = ExpressionCategory.Removed;
			return (ExpressionCategory?)(object)0;
			IL_05b1:
			expressionCategory = ExpressionCategory.Inserted;
			return (ExpressionCategory?)(object)0;
			IL_075d:
			if (!(touchCommandId == text))
			{
				return (ExpressionCategory?)(object)0;
			}
			goto IL_063e;
			IL_077c:
			if (!(touchCommandId == text3))
			{
				goto IL_00d5;
			}
			goto IL_06fc;
			IL_00d5:
			return (ExpressionCategory?)(object)0;
			IL_04ca:
			expressionCategory = ExpressionCategory.EroZoneTormented;
			return (ExpressionCategory?)(object)0;
			IL_06fc:
			expressionCategory = ExpressionCategory.BodyTouched;
			return (ExpressionCategory?)(object)0;
			IL_07ba:
			if (!(touchCommandId == text5))
			{
				return (ExpressionCategory?)(object)0;
			}
			goto IL_05b1;
			IL_073e:
			if (!(touchCommandId == text4))
			{
				return (ExpressionCategory?)(object)0;
			}
			goto IL_069d;
			IL_063e:
			expressionCategory = ExpressionCategory.EroZoneTouched;
			return (ExpressionCategory?)(object)0;
			IL_079b:
			if (!(touchCommandId == text2))
			{
				return (ExpressionCategory?)(object)0;
			}
			goto IL_04ca;
		}

		public static B2Context? GetB2ContextForTouch(string touchCommandId)
		{
			//IL_006f: Expected VT, but got I4
			//IL_0344: Expected VT, but got I4
			//IL_02e5: Expected VT, but got I4
			//IL_0240: Expected VT, but got I4
			//IL_0162: Expected VT, but got I4
			//IL_01c1: Expected VT, but got I4
			//IL_029f: Expected VT, but got I4
			//IL_00b9: Expected VT, but got I4
			//IL_011c: Expected VT, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
			object obj = default;
			B2Context? b2Context;
			if ((nint)obj > 850195808)
			{
				if ((nint)obj > 1337015075)
				{
					if ((long)obj == 2526987215L)
					{
						if (touchCommandId == "touch.dildo_stop")
						{
							goto IL_01ad;
						}
					}
					else
					{
						if ((long)obj == 3184893988L)
						{
							if (!(touchCommandId == "touch.dildo_torment"))
							{
								return (B2Context?)(object)0;
							}
							goto IL_028b;
						}
						if ((long)obj == 3850182086L && touchCommandId == "touch.pussy_lick")
						{
							b2Context = B2Context.PussyLick;
							return (B2Context?)(object)0;
						}
					}
				}
				else
				{
					if ((nint)obj == 919547676)
					{
						if (!(touchCommandId == "touch.dildo_in"))
						{
							return (B2Context?)(object)0;
						}
						goto IL_022c;
					}
					if ((nint)obj == 1337015075 && touchCommandId == "touch.vibe_stop")
					{
						goto IL_01ad;
					}
				}
			}
			else
			{
				if ((nint)obj <= 409124841)
				{
					if ((nint)obj == 235665911)
					{
						if (!(touchCommandId == "touch.vibe_remove"))
						{
							return (B2Context?)(object)0;
						}
					}
					else if ((nint)obj != 409124841 || !(touchCommandId == "touch.dildo_out"))
					{
						goto IL_0069;
					}
					b2Context = B2Context.ToyRemove;
					return (B2Context?)(object)0;
				}
				if ((nint)obj == 430957990)
				{
					if (touchCommandId == "touch.vibe_attach")
					{
						goto IL_022c;
					}
				}
				else if ((nint)obj == 850195808 && touchCommandId == "touch.vibe_torment")
				{
					goto IL_028b;
				}
			}
			goto IL_0069;
			IL_028b:
			b2Context = B2Context.ToyTorment;
			return (B2Context?)(object)0;
			IL_022c:
			b2Context = B2Context.ToyInsertion;
			return (B2Context?)(object)0;
			IL_01ad:
			b2Context = B2Context.ToyStop;
			return (B2Context?)(object)0;
			IL_0069:
			return (B2Context?)(object)0;
		}

		public unsafe static ExpressionTokens GetTokens_B2(B2Context ctx, SubmissionLevel sub, ArousalLevel arousal, OrgasmStage orgasm)
		{
			//IL_0059: Expected native int or pointer, but got VT
			//IL_006b: Expected native int or pointer, but got VT
			//IL_007d: Expected native int or pointer, but got VT
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			if (ctx <= B2Context.Orgasm)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rdx_v2+46DF30+ctx @ rdx (Reception.Data.B2Context)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v55 @ rcx_v5 (should have been resolved before IL gen)");
			}
			ExpressionTokens tokens_B2_Default = GetTokens_B2_Default(sub, arousal);
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, tokens_B2_Default.head);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, tokens_B2_Default.eye);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, tokens_B2_Default.blush);
			return expressionTokens;
		}

		private unsafe static ExpressionTokens GetTokens_B2_Default(SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0124: Expected native int or pointer, but got VT
			//IL_012e: Expected native int or pointer, but got VT
			//IL_0138: Expected native int or pointer, but got VT
			//IL_0177: Expected native int or pointer, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ADE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ExpressionTokens expressionTokens = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			string eye;
			string eyebrow;
			if (sub != SubmissionLevel.High)
			{
				switch (arousal)
				{
				default:
					eye = "5-1";
					eyebrow = "3";
					break;
				case ArousalLevel.Mid:
					eye = "6-1";
					eyebrow = "3";
					break;
				case ArousalLevel.Low:
					eye = "6-1";
					eyebrow = "3";
					break;
				}
			}
			else
			{
				if (arousal != ArousalLevel.Low)
				{
					if (arousal != ArousalLevel.Mid)
					{
						eye = "5-1";
						eyebrow = "1";
						goto IL_015a;
					}
					eyebrow = "2";
				}
				else
				{
					eyebrow = "3";
				}
				eye = "1-1";
			}
			goto IL_015a;
			IL_015a:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens("Head1", eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
		}

		private static B2Context DetermineB2ContextFromState(GameState state)
		{
			//IL_00f9: Expected I4, but got Obj
			//IL_00bc: Expected Obj, but got I4
			//IL_00cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d4: Expected I4, but got Unknown
			if (state != null)
			{
				if (!state.isAfterOrgasm && !state.isOrgasming)
				{
					if (state.fartFaceTurnsLeft <= 0)
					{
						if (!state.dildoAttached)
						{
							object obj = 0 - (state.vibeAttached ? 1 : 0);
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb eax,eax\"");
							return (B2Context)(obj & 0xD);
						}
						return B2Context.ToyStop;
					}
					return B2Context.FartAfter;
				}
				return B2Context.Orgasm;
			}
			NullReferenceException ex = new NullReferenceException();
			return (B2Context)ex;
		}

		public unsafe static ExpressionTokens? ResolveCurrent(GameState state)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0f3a: Expected Obj, but got I4
			//IL_0ec1: Expected Obj, but got I4
			//IL_0ef9: Expected VT, but got Obj
			//IL_0016: Expected Obj, but got I
			//IL_136d: Invalid comparison between F4 and I
			//IL_002d: Expected Obj, but got I4
			//IL_0f8e: Invalid comparison between F4 and I
			//IL_006b: Invalid comparison between F4 and I
			//IL_00a6: Expected Obj, but got I4
			//IL_00af: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b4: Expected I4, but got Unknown
			//IL_00e3: Invalid comparison between F4 and I
			//IL_010b: Invalid comparison between F4 and I
			//IL_0133: Invalid comparison between F4 and I
			//IL_016e: Expected Obj, but got I4
			//IL_0177: Unknown result type (might be due to invalid IL or missing references)
			//IL_017c: Expected I4, but got Unknown
			//IL_124f: Expected VT, but got Ref
			//IL_1162: Expected Obj, but got VT
			//IL_1192: Expected VT, but got Obj
			//IL_0406: Expected Obj, but got I
			//IL_0c92: Expected Obj, but got I
			//IL_024f: Expected Obj, but got I
			//IL_1394: Expected VT, but got Ref
			//IL_043c: Expected Obj, but got I
			//IL_1275: Expected Obj, but got I4
			//IL_1270: Expected native int or pointer, but got VT
			//IL_0f07: Expected VT, but got Obj
			//IL_029d: Expected Obj, but got I
			//IL_12bd: Expected VT, but got Ref
			//IL_048a: Expected Obj, but got I
			//IL_0622: Expected Obj, but got I
			//IL_0330: Expected Obj, but got I
			//IL_037f: Expected F4, but got I
			//IL_037f: Expected F4, but got I
			//IL_0391: Expected VT, but got Ref
			//IL_066e: Expected Obj, but got I
			//IL_067e: Expected Obj, but got I
			//IL_109d: Expected VT, but got Ref
			//IL_03ca: Expected Obj, but got I4
			//IL_03f8: Expected VT, but got Obj
			//IL_10ee: Expected Obj, but got I4
			//IL_10e9: Expected native int or pointer, but got VT
			//IL_10fc: Expected VT, but got Ref
			//IL_059f: Expected VT, but got I4
			//IL_088b: Expected Obj, but got I
			//IL_09ec: Expected Obj, but got I
			//IL_06c4: Expected Obj, but got I
			//IL_0a35: Expected Obj, but got I
			//IL_0a4b: Invalid comparison between VT and I4
			//IL_0aca: Expected VT, but got Ref
			//IL_0adb: Invalid comparison between F4 and I
			//IL_0a6d: Expected VT, but got Ref
			//IL_11f5: Expected Ref, but got VT
			//IL_1207: Expected VT, but got Ref
			//IL_0b12: Invalid comparison between F4 and I
			//IL_075c: Expected Obj, but got I
			//IL_095e: Expected Obj, but got VT
			//IL_0967: Invalid comparison between VT and I4
			//IL_0824: Expected I4, but got Obj
			//IL_0824: Expected I4, but got Obj
			//IL_0796: Expected Obj, but got I
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			obj = 0;
			IntPtr intPtr = default;
			SubmissionLevel submissionLevel;
			ArousalLevel arousal;
			OrgasmStage orgasmStage = default;
			ExpressionTokens? expressionTokens = default;
			ExpressionTokens expressionTokens2;
			string eye;
			string head;
			string eyebrow;
			string text2 = default;
			string text3 = default;
			ExpressionTokens value4;
			string lastCumshotBodyPart;
			bool expFullNotified;
			ExpressionTokens expressionTokens5;
			B2Context ctx;
			GameState gameState;
			if (intPtr != (IntPtr)0)
			{
				ObedienceCategory category = ((GameState)(nint)intPtr).GetCategory();
				bool flag = category == ObedienceCategory.Low;
				submissionLevel = SubmissionLevel.Low;
				if (!flag)
				{
					object obj3 = category - 1;
					bool flag2 = obj3 == null;
					bool flag3 = !flag2;
					submissionLevel = (SubmissionLevel)((flag3 ? 1 : 0) + 1);
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+50]");
				if (!(33f > 0f))
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+50]");
					bool flag4 = 75f < 0f;
					float num = 75f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+50]");
					float num2 = num - 0f;
					bool flag5 = num2 == 0f;
					object obj4 = flag4 | flag5;
					arousal = (ArousalLevel)(obj4 + 1);
				}
				else
				{
					_ = 0;
					arousal = ArousalLevel.Low;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
				B2Context b2Context;
				if (30f < 0f)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
					if (55f < 0f)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
						if (85f < 0f)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
							bool flag6 = 100f < 0f;
							float num3 = 100f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
							float num4 = num3 - 0f;
							bool flag7 = num4 == 0f;
							object obj5 = flag6 | flag7;
							b2Context = (B2Context)(obj5 + 3);
						}
						else
						{
							_ = 2;
							b2Context = B2Context.Detected;
						}
					}
					else
					{
						_ = 1;
						b2Context = B2Context.GuestApproaching;
					}
				}
				else
				{
					_ = 0;
					b2Context = B2Context.Default;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
				if ((nint)0 != 4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C8]");
					if ((nint)0 == 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C5]");
						if ((nint)0 == 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
							if ((nint)0 == 5)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
									string text = (string)0;
									B2Context b2Context2 = B2Context.Default;
									B2Context b2Context3 = B2Context.Default;
									while (true)
									{
										B2Context b2Context4 = b2Context2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+18]");
										if ((nint)b2Context4 >= (nint)0)
										{
											break;
										}
										B2Context b2Context5 = b2Context3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+18]");
										if ((nint)b2Context5 < (nint)0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+20+v582 @ rcx_v114 (Reception.Data.B2Context)*8]");
											object obj6 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+20+v582 @ rcx_v114 (Reception.Data.B2Context)*8]");
											if ((nint)0 != 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v973 @ rdx_v51+18]");
												if ((nint)0 != 0)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v973 @ rdx_v51+2C]");
													if ((nint)0 == 2)
													{
														if (((GameState)(nint)intPtr).IsMasturbating)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+28]");
															nint num5 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+50]");
															nint num6 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
															ExpressionTokens tokens_GuestServiceMasturbation = GetTokens_GuestServiceMasturbation((int)num5, num6, 0f, (byte)orgasmStage != 0);
															ExpressionTokens value = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
															_ = tokens_GuestServiceMasturbation.head;
															_ = tokens_GuestServiceMasturbation.eye;
															_ = tokens_GuestServiceMasturbation.blush;
															expressionTokens = value;
															gameState = (GameState)0;
															state.expFullNotified = false;
															state.lastCumshotBodyPart = null;
															state.levelUpThisSession = false;
															return (ExpressionTokens?)(object)state;
														}
														break;
													}
												}
											}
											b2Context3++;
											b2Context2 = b2Context3;
											continue;
										}
										goto IL_0ef9;
									}
								}
							}
							GuestServiceContext guestServiceContext = ResolveGuestServiceContextFromState((GameState)(nint)intPtr);
							if (guestServiceContext == GuestServiceContext.GuestTouching)
							{
								ObedienceTier tier = ((GameState)(nint)intPtr).GetTier();
								bool flag8 = tier == ObedienceTier.Tier5;
								B2Context b2Context6 = B2Context.GuestApproaching;
								if (!flag8)
								{
									bool flag9 = tier != ObedienceTier.Tier6;
									b2Context6 = B2Context.Default;
									if (!flag9)
									{
										b2Context6 = B2Context.Detected;
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD5]");
								if ((nint)0 == 0)
								{
									_ = 1;
								}
								expressionTokens2 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
								_ = 0;
								_ = 0;
								_ = 0;
								if (b2Context6 != B2Context.Default)
								{
									if (b2Context6 != B2Context.GuestApproaching)
									{
										eye = "3-3";
										head = "Head1";
										goto IL_132b;
									}
									eye = "1-1";
									eyebrow = "5";
									head = "Head1";
								}
								else
								{
									eye = "4";
									eyebrow = "2";
									head = "Head1";
								}
								goto IL_1254;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
								string text = (string)0;
								B2Context b2Context7 = B2Context.Default;
								B2Context b2Context8 = B2Context.Default;
								while (true)
								{
									B2Context b2Context9 = b2Context7;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+18]");
									if ((nint)b2Context9 >= (nint)0)
									{
										break;
									}
									B2Context b2Context10 = b2Context8;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+18]");
									if ((nint)b2Context10 < (nint)0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+20+v1112 @ rcx_v94 (Reception.Data.B2Context)*8]");
										object obj7 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ r9_v22 (System.String)+20+v1112 @ rcx_v94 (Reception.Data.B2Context)*8]");
										if ((nint)0 != 0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1217 @ rdx_v45+18]");
											if ((nint)0 != 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1217 @ rdx_v45+20]");
												if ((nint)0 != 0)
												{
													ExpressionTokens expressionTokens3 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
													_ = 0;
													_ = 0;
													_ = 0;
													string eyebrow2;
													switch (submissionLevel)
													{
													default:
														text = "3-1";
														eyebrow2 = "1";
														break;
													case SubmissionLevel.Mid:
														text = "4";
														eyebrow2 = "3";
														break;
													case SubmissionLevel.Low:
														text = "2-1";
														eyebrow2 = "2";
														break;
													}
													System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens3, new ExpressionTokens("Head1", eyebrow2, text, (string)orgasmStage, text2, text3));
													ExpressionTokens value2 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-40]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-50]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-30]");
													_ = 0;
													expressionTokens = value2;
													_ = 0;
													_ = 0;
													_ = 0;
													_ = 0;
													expressionTokens = (ExpressionTokens?)(object)0;
													break;
												}
											}
										}
										b2Context8++;
										b2Context7 = b2Context8;
										continue;
									}
									goto IL_0ef9;
								}
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+55]");
							if ((nint)0 == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+56]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD5]");
									if ((nint)0 == 0)
									{
										_ = 1;
									}
									expressionTokens2 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
									_ = 0;
									_ = 0;
									_ = 0;
									if (b2Context != B2Context.Default)
									{
										if (b2Context != B2Context.GuestApproaching)
										{
											if (b2Context != B2Context.Detected)
											{
												eye = "2-2";
												eyebrow = "2";
												head = "Head1";
												goto IL_1254;
											}
											eye = "3-3";
										}
										else
										{
											eye = "3-1";
										}
									}
									else
									{
										eye = "1-1";
									}
									eyebrow = "3";
									head = "Head1";
									goto IL_1254;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
								if ((nint)0 != 3)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+D0]");
									if ((nint)0 == 0)
									{
										if (!((GameState)(nint)intPtr).IsMasturbating)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
											if ((nint)0 != 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+A8]");
												object obj8 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1106 @ r8_v32+18]");
												string text = (string)0;
												B2Context b2Context11 = B2Context.Default;
												for (B2Context b2Context12 = B2Context.Default; (nint)b2Context11 < (nint)text; b2Context12++, b2Context11 = b2Context12)
												{
													if ((nint)b2Context12 < (nint)text)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1106 @ r8_v32+20+v1113 @ rcx_v84 (Reception.Data.B2Context)*8]");
														object obj9 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1106 @ r8_v32+20+v1113 @ rcx_v84 (Reception.Data.B2Context)*8]");
														if ((nint)0 == 0)
														{
															continue;
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1740 @ rdx_v39+18]");
														if ((nint)0 == 0)
														{
															continue;
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1740 @ rdx_v39+2C]");
														if ((nint)0 != 2)
														{
															continue;
														}
														goto IL_0753;
													}
													goto IL_0ef9;
												}
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+54]");
											if ((nint)0 == 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
												if ((nint)0 == 5)
												{
													bool isMasturbating = ((GameState)(nint)intPtr).IsMasturbating;
													if (isMasturbating)
													{
														goto IL_0bb2;
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
													if ((nint)0 == 5)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C6]");
														if ((nint)0 != (isMasturbating ? 1 : 0))
														{
															goto IL_0bb2;
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+60]");
														if ((nint)0 == 5)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C6]");
															if ((nint)0 == (isMasturbating ? 1 : 0))
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+64]");
																(int, int) tuple = OutfitHelper.ToIndices(OutfitState.Top1Bot2);
																object obj10 = tuple >> 32;
																if (tuple != ((int, int))(object)1 || ((nint)obj10 != 1 && (nint)obj10 != 2))
																{
																	goto IL_0bb2;
																}
															}
														}
													}
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+E0]");
												if ((nint)0 == 0)
												{
													ObedienceTier tier2 = ((GameState)(nint)intPtr).GetTier();
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+64]");
													ExpressionTokens? tokens_OutfitExposed = GetTokens_OutfitExposed((OutfitState)(int)(&expressionTokens), 0, 0f);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2103 @ rax_v92 (System.Nullable`1<Reception.Data.ExpressionTokens>)+10]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2103 @ rax_v92 (System.Nullable`1<Reception.Data.ExpressionTokens>)+20]");
													obj = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2103 @ rax_v92 (System.Nullable`1<Reception.Data.ExpressionTokens>)+30]");
													_ = 0;
													if ((ExpressionTokens)tokens_OutfitExposed != (ExpressionTokens)(object)0)
													{
														ExpressionTokens? expressionTokens4 = (ExpressionTokens?)(object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
														ExpressionTokens value3 = ((ExpressionTokens?*)expressionTokens4)->Value;
														value4 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-70]");
														_ = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-80]");
														_ = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-60]");
														_ = 0;
														lastCumshotBodyPart = null;
														expFullNotified = false;
														goto IL_114d;
													}
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C4]");
												if ((nint)0 != 0)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C3]");
													if ((nint)0 != 0)
													{
														expressionTokens2 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
														if (!(34f > 0f))
														{
															_ = 0;
															_ = 0;
															_ = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+34]");
															if (!(67f > 0f))
															{
																eye = "1-3";
																head = "Head1";
																goto IL_132b;
															}
															eye = "3-3";
															eyebrow = "5";
															head = "Head1";
														}
														else
														{
															_ = 0;
															_ = 0;
															_ = 0;
															eye = "3-1";
															eyebrow = "3";
															head = "Head1";
														}
														goto IL_1254;
													}
												}
												SubmissionLevel sub = submissionLevel;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+A8]");
												expressionTokens5 = GetTokens_WorkFocus(sub, ArousalLevel.Low);
												goto IL_0e87;
											}
										}
										goto IL_0bb2;
									}
								}
							}
						}
					}
					expressionTokens5 = ExpressionTokens.HeadOnly("Head3");
					goto IL_0e87;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C8]");
				if ((nint)0 == 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C7]");
					if ((nint)0 == 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+84]");
						if ((nint)0 <= (nint)0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C2]");
							if ((nint)0 == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+C3]");
								if ((nint)0 == 0)
								{
									ctx = B2Context.Default;
									goto IL_1339;
								}
							}
							ctx = B2Context.ToyStop;
						}
						else
						{
							ctx = B2Context.FartAfter;
						}
						goto IL_1339;
					}
				}
				ctx = B2Context.Orgasm;
				goto IL_1339;
			}
			gameState = (GameState)0;
			_ = 0;
			state.expFullNotified = false;
			state.lastCumshotBodyPart = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+10]");
			state.levelUpThisSession = false;
			return (ExpressionTokens?)(object)state;
			IL_1339:
			expressionTokens5 = GetTokens_B2(ctx, submissionLevel, arousal, orgasmStage);
			goto IL_0e87;
			IL_0e87:
			_ = expressionTokens5.head;
			_ = expressionTokens5.eye;
			_ = expressionTokens5.blush;
			lastCumshotBodyPart = null;
			expFullNotified = false;
			goto IL_1241;
			IL_0ef9:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (ExpressionTokens?)(object)ex;
			IL_11bb:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ rdx (Il2CppMethodInfo)+88]");
			GuestServiceContext guestServiceContext2;
			if ((nint)0 != 0)
			{
				GuestServiceContext context = guestServiceContext2;
				SubmissionLevel sub2 = submissionLevel;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+A0]");
				expressionTokens5 = GetTokens_GuestService(context, sub2, OrgasmStage.Low, (byte)orgasmStage != 0, (byte)(int)text2 != 0, (int)text3);
				goto IL_0e87;
			}
			goto IL_11de;
			IL_1254:
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens(head, eyebrow, eye, (string)orgasmStage, text2, text3));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-50]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-30]");
			_ = 0;
			lastCumshotBodyPart = null;
			expFullNotified = false;
			goto IL_1241;
			IL_114d:
			expressionTokens = value4;
			gameState = (GameState)expressionTokens;
			state.expFullNotified = expFullNotified;
			state.lastCumshotBodyPart = lastCumshotBodyPart;
			state.levelUpThisSession = false;
			return (ExpressionTokens?)(object)state;
			IL_11de:
			guestServiceContext2 = GuestServiceContext.GuestTouching;
			goto IL_11bb;
			IL_1241:
			value4 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
			goto IL_114d;
			IL_0bb2:
			expressionTokens5 = GetTokens_ShamefulPose(submissionLevel, arousal);
			goto IL_0e87;
			IL_132b:
			eyebrow = "1";
			goto IL_1254;
			IL_0753:
			GuestServiceContext guestServiceContext3 = ResolveGuestServiceContextFromState((GameState)(nint)intPtr);
			bool flag10 = guestServiceContext3 != GuestServiceContext.GuestTouching;
			guestServiceContext2 = guestServiceContext3;
			if (flag10)
			{
				goto IL_11bb;
			}
			ObedienceTier tier3 = ((GameState)(nint)intPtr).GetTier();
			if (tier3 == ObedienceTier.Tier5)
			{
				submissionLevel = SubmissionLevel.Mid;
			}
			else
			{
				bool flag11 = tier3 != ObedienceTier.Tier6;
				submissionLevel = SubmissionLevel.Low;
				if (!flag11)
				{
					submissionLevel = SubmissionLevel.High;
				}
			}
			goto IL_11de;
		}

		private static bool HasAnyDetectedGuest(GameState state)
		{
			//IL_0038: Expected Obj, but got I4
			//IL_0109: Expected I4, but got Obj
			//IL_00e5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ea: Expected Obj, but got Unknown
			if (state.guests != null)
			{
				GuestGameState[] guests = state.guests;
				object obj = 0;
				while ((nint)obj < guests.Length)
				{
					if ((nint)obj < guests.Length)
					{
						GuestGameState guestGameState = guests[obj];
						if (guests[obj] == null || !guestGameState.isOccupied || !guestGameState.isExposed)
						{
							obj++;
							continue;
						}
						return true;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
			}
			return false;
		}

		private static bool HasAnyGuestInStep3(GameState state)
		{
			//IL_0038: Expected Obj, but got I4
			//IL_0106: Expected I4, but got Obj
			//IL_00e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e7: Expected Obj, but got Unknown
			if (state.guests != null)
			{
				GuestGameState[] guests = state.guests;
				object obj = 0;
				while ((nint)obj < guests.Length)
				{
					if ((nint)obj < guests.Length)
					{
						GuestGameState guestGameState = guests[obj];
						if (guests[obj] == null || !guestGameState.isOccupied || guestGameState.route1Status != GuestRoute1Status.AtCounter)
						{
							obj++;
							continue;
						}
						return true;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
			}
			return false;
		}

		private static GuestServiceContext ResolveGuestServiceContextFromState(GameState state)
		{
			//IL_0038: Expected Obj, but got I4
			//IL_014d: Expected I4, but got Obj
			//IL_0129: Unknown result type (might be due to invalid IL or missing references)
			//IL_012e: Expected Obj, but got Unknown
			if (state.guests != null)
			{
				GuestGameState[] guests = state.guests;
				object obj = 0;
				while ((nint)obj < guests.Length)
				{
					if ((nint)obj < guests.Length)
					{
						GuestGameState guestGameState = guests[obj];
						if (guests[obj] == null || !guestGameState.isOccupied || guestGameState.route1Status != GuestRoute1Status.AtCounter || (guestGameState.actionState != GuestActionState.GrabBoob && guestGameState.actionState != GuestActionState.SuckBoob))
						{
							obj++;
							continue;
						}
						return GuestServiceContext.GuestTouching;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (GuestServiceContext)ex;
				}
			}
			return GuestServiceContext.Default;
		}

		public unsafe static ExpressionTokens? GetTokens_Refusal(DanaPose pose, ObedienceTier tier)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_01ab: Expected VT, but got Ref
			//IL_01d9: Expected native int or pointer, but got VT
			//IL_01ec: Expected VT, but got Ref
			//IL_01fa: Expected VT, but got Ref
			//IL_0241: Expected native int or pointer, but got VT
			//IL_028c: Expected VT, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			string eye;
			string eyebrow;
			string head;
			if (tier != ObedienceTier.Tier4)
			{
				if (tier == ObedienceTier.Tier3)
				{
					((DanaPose*)(int)pose)->value__ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-19]");
					_ = 0;
					goto IL_0287;
				}
				if (tier != ObedienceTier.Tier5)
				{
					IntPtr intPtr = default;
					if (intPtr != (IntPtr)1 && intPtr != (IntPtr)2)
					{
						if (intPtr != (IntPtr)3 && intPtr != (IntPtr)4)
						{
							eye = "4";
							eyebrow = "3";
							goto IL_018f;
						}
						head = "Head2";
						eye = "1-3";
						eyebrow = "2";
					}
					else
					{
						head = "Head2";
						eye = "2-5";
						eyebrow = "2";
					}
					goto IL_019d;
				}
				eye = "1-2";
				eyebrow = "2";
			}
			else
			{
				eye = "5-1";
				eyebrow = "3";
			}
			goto IL_018f;
			IL_0287:
			return (ExpressionTokens?)(object)pose;
			IL_019d:
			ExpressionTokens expressionTokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 17));
			_ = 0;
			_ = 0;
			_ = 0;
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			ExpressionTokens value = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 39));
			ExpressionTokens? expressionTokens2 = (ExpressionTokens?)(object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-1]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-11]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+F]");
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens?(value));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-49]");
			((DanaPose*)(int)pose)->value__ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-39]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-29]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-19]");
			_ = 0;
			goto IL_0287;
			IL_018f:
			head = "Head1";
			goto IL_019d;
		}

		private static bool IsShamefulPoseState(GameState state)
		{
			//IL_01ac: Expected I4, but got Obj
			//IL_0136: Expected Obj, but got VT
			//IL_013f: Invalid comparison between VT and I4
			//IL_015e: Invalid comparison between Obj and VT
			if (state != null)
			{
				if (!state.isAssShaking && (state.currentDanaPose != DanaPose.C || !state.IsMasturbating))
				{
					if (state.currentDanaPose == DanaPose.C)
					{
						if (state.isParadeRest)
						{
							goto IL_0198;
						}
						if (state.currentDanaPose == DanaPose.C && !state.isParadeRest)
						{
							(int, int) tuple = OutfitHelper.ToIndices(state.currentOutfit);
							object obj = tuple >> 32;
							if (tuple != ((int, int))(object)1 || (obj != (object)tuple && (nint)obj != 2))
							{
								goto IL_0198;
							}
						}
					}
					return false;
				}
				goto IL_0198;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0198:
			return true;
		}

		public static ExpressionRotationMode GetRotationMode(GameState state)
		{
			//IL_00d3: Expected Obj, but got I4
			//IL_00dc: Expected Obj, but got I4
			//IL_0230: Expected Obj, but got I4
			//IL_03c5: Expected I4, but got Obj
			//IL_0186: Unknown result type (might be due to invalid IL or missing references)
			//IL_018b: Expected Obj, but got Unknown
			//IL_02dd: Unknown result type (might be due to invalid IL or missing references)
			//IL_02e2: Expected Obj, but got Unknown
			//IL_038e: Expected Obj, but got I4
			//IL_03a1: Unknown result type (might be due to invalid IL or missing references)
			//IL_03a6: Expected I4, but got Unknown
			if (state != null && state.currentDanaPose != DanaPose.B2 && !state.isAfterOrgasm && !state.vibeMeltdown)
			{
				if (state.currentDanaPose == DanaPose.C && state.guests != null)
				{
					GuestGameState[] guests = state.guests;
					object obj = 0;
					object obj2 = 0;
					while ((nint)obj < guests.Length)
					{
						if ((nint)obj2 < guests.Length)
						{
							GuestGameState guestGameState = guests[obj2];
							if (guests[obj2] == null || !guestGameState.isOccupied || guestGameState.route1Status != GuestRoute1Status.AtCounter)
							{
								obj2++;
								obj = obj2;
								continue;
							}
							if (state.IsMasturbating)
							{
								return ExpressionRotationMode.GuestServiceMasturbation;
							}
							break;
						}
						goto IL_03b7;
					}
				}
				GuestServiceContext guestServiceContext = ResolveGuestServiceContextFromState(state);
				if (guestServiceContext != GuestServiceContext.GuestTouching)
				{
					if (state.guests != null)
					{
						GuestGameState[] guests2 = state.guests;
						object obj3 = 0;
						while ((nint)obj3 < guests2.Length)
						{
							if ((nint)obj3 < guests2.Length)
							{
								GuestGameState guestGameState2 = guests2[obj3];
								if (guests2[obj3] == null || !guestGameState2.isOccupied || !guestGameState2.isExposed)
								{
									obj3++;
									continue;
								}
								goto IL_03b1;
							}
							goto IL_03b7;
						}
					}
					if (!state.isInBlowjob)
					{
						if (state.isInSex)
						{
							return ExpressionRotationMode.Sex;
						}
						if (state.currentDanaPose != DanaPose.B1 && !state.isDisturbed)
						{
							bool isMasturbating = state.IsMasturbating;
							object obj4 = 0 - (isMasturbating ? 1 : 0);
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb eax,eax\"");
							return (ExpressionRotationMode)(obj4 & 2);
						}
					}
				}
			}
			goto IL_03b1;
			IL_03b1:
			return ExpressionRotationMode.None;
			IL_03b7:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (ExpressionRotationMode)ex;
		}

		public unsafe static ExpressionTokens? GetSexRotationToken(int index, float orgasm)
		{
			//IL_0143: Invalid comparison between F4 and Obj
			//IL_000e: Invalid comparison between F4 and Obj
			//IL_0083: Unknown result type (might be due to invalid IL or missing references)
			//IL_0088: Expected Obj, but got Unknown
			//IL_0092: Unknown result type (might be due to invalid IL or missing references)
			//IL_0097: Expected Obj, but got Unknown
			//IL_00a1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a6: Expected Obj, but got Unknown
			//IL_0135: Expected VT, but got Obj
			//IL_002e: Invalid comparison between F4 and Obj
			//IL_00d4: Expected VT, but got Ref
			//IL_00e1: Expected I4, but got VT
			//IL_013a: Expected VT, but got I4
			object obj = default;
			ExpressionTokens[] array;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)30f) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
			{
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)55f) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
				{
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)85f) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
					{
						((int*)index)->m_value = 0;
						_ = 0;
						_ = 0;
						_ = 0;
						goto IL_0135;
					}
					array = SexRotationHigh;
				}
				else
				{
					array = SexRotationMid;
				}
			}
			else
			{
				array = SexRotationLow;
			}
			object obj3 = default;
			object obj2 = obj3 % array.Length;
			object obj4 = obj2 + array.Length;
			object obj5 = obj4 % array.Length;
			if ((nint)obj5 < array.Length)
			{
				object obj6 = default;
				ExpressionTokens? expressionTokens = (ExpressionTokens)(&obj6);
				((int*)index)->m_value = (int)expressionTokens;
				_ = 0;
				_ = 0;
				_ = 0;
				goto IL_0135;
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (ExpressionTokens?)(object)ex;
			IL_0135:
			return (ExpressionTokens?)(object)index;
		}

		public unsafe static ExpressionTokens GetMasturbationRotationToken(int index, SubmissionLevel sub, ArousalLevel arousal)
		{
			//IL_0102: Expected Obj, but got I4
			//IL_010b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0110: Expected Obj, but got Unknown
			//IL_0119: Unknown result type (might be due to invalid IL or missing references)
			//IL_011e: Expected Obj, but got Unknown
			//IL_0126: Unknown result type (might be due to invalid IL or missing references)
			//IL_012b: Expected Obj, but got Unknown
			//IL_0166: Unknown result type (might be due to invalid IL or missing references)
			//IL_016b: Expected Obj, but got Unknown
			//IL_00c6: Expected native int or pointer, but got VT
			//IL_01c2: Expected native int or pointer, but got VT
			//IL_01cf: Expected native int or pointer, but got VT
			//IL_01e7: Expected VT, but got Obj
			//IL_002a: Unknown result type (might be due to invalid IL or missing references)
			//IL_002f: Expected Obj, but got Unknown
			//IL_003d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0042: Expected Obj, but got Unknown
			//IL_006c: Expected Obj, but got I
			//IL_0081: Expected Obj, but got I
			//IL_007c: Expected native int or pointer, but got VT
			//IL_0091: Expected Obj, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AE3]");
			bool flag = (nint)0 == 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			int num = index >> 31;
			object obj = index + num;
			object obj2 = 1 - obj;
			object obj3 = obj2 * 2;
			object obj4 = index + obj3;
			object obj5 = obj4 + obj2;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			object obj6 = obj >> 31;
			object obj7 = obj + obj6;
			object obj8 = obj7 * 2;
			object obj9 = obj7 + obj8;
			object obj10 = obj5 - obj9;
			string eye;
			ExpressionTokens expressionTokens = default;
			string blush;
			if (flag)
			{
				ExpressionTokens tokens_ShamefulPose = GetTokens_ShamefulPose(sub, arousal);
				eye = tokens_ShamefulPose.eye;
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, tokens_ShamefulPose.head);
				blush = tokens_ShamefulPose.blush;
			}
			else
			{
				ExpressionTokens[] masturbationRotationExtra = MasturbationRotationExtra;
				if (MasturbationRotationExtra == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (ExpressionTokens)ex;
				}
				object obj11 = obj10 - 1;
				object obj12 = obj11 * 2;
				object obj13 = obj11 + obj12;
				object obj14 = obj13 + obj13;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v8 (Reception.Data.ExpressionTokens[])+30+v133 @ rax_v21*8]");
				eye = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v8 (Reception.Data.ExpressionTokens[])+20+v133 @ rax_v21*8]");
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, (string)0);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v8 (Reception.Data.ExpressionTokens[])+40+v133 @ rax_v21*8]");
				blush = (string)0;
			}
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, eye);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, blush);
			return expressionTokens;
		}

		unsafe static ExpressionResolver()
		{
			//IL_0008: Expected VT, but got Ref
			//IL_0082: Expected VT, but got Ref
			//IL_00b3: Expected native int or pointer, but got VT
			//IL_010e: Expected VT, but got Ref
			//IL_013f: Expected native int or pointer, but got VT
			//IL_0175: Expected native int or pointer, but got VT
			//IL_017f: Expected native int or pointer, but got VT
			//IL_0189: Expected native int or pointer, but got VT
			//IL_01e3: Expected VT, but got Ref
			//IL_0214: Expected native int or pointer, but got VT
			//IL_026f: Expected VT, but got Ref
			//IL_02a0: Expected native int or pointer, but got VT
			//IL_02df: Expected VT, but got Ref
			//IL_0310: Expected native int or pointer, but got VT
			//IL_034f: Expected VT, but got Ref
			//IL_0380: Expected native int or pointer, but got VT
			//IL_03db: Expected VT, but got Ref
			//IL_040c: Expected native int or pointer, but got VT
			//IL_044b: Expected VT, but got Ref
			//IL_047c: Expected native int or pointer, but got VT
			ExpressionTokens expressionTokens2 = default;
			ExpressionTokens expressionTokens = (ExpressionTokens)(&expressionTokens2);
			ExpressionTokens[] sexRotationLow = new ExpressionTokens[3];
			string mouth = default;
			string blush = default;
			string despise = default;
			ExpressionTokens expressionTokens3 = new ExpressionTokens("Head1", "3", "1-1", mouth, blush, despise);
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			ExpressionTokens expressionTokens4 = new ExpressionTokens("Head1", "3", "1-1", mouth, blush, despise);
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-80]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-70]");
			_ = 0;
			ExpressionTokens expressionTokens5 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref expressionTokens2, 96));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens5, new ExpressionTokens("Head1", "3", "3-1", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-50]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-40]");
			_ = 0;
			SexRotationLow = sexRotationLow;
			ExpressionTokens[] sexRotationMid = new ExpressionTokens[3];
			ExpressionTokens expressionTokens6 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref expressionTokens2, 48));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens6, new ExpressionTokens("Head1", "3", "3-1", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)-10]");
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			expressionTokens2 = new ExpressionTokens("Head1", "3", "3-1", mouth, blush, despise);
			_ = expressionTokens.head;
			_ = expressionTokens.eye;
			_ = expressionTokens.blush;
			ExpressionTokens expressionTokens7 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 48));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens7, new ExpressionTokens("Head1", "5", "3-1", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+50]");
			_ = 0;
			SexRotationMid = sexRotationMid;
			ExpressionTokens[] sexRotationHigh = new ExpressionTokens[3];
			ExpressionTokens expressionTokens8 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 96));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens8, new ExpressionTokens("Head1", "3", "3-3", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+70]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+80]");
			_ = 0;
			ExpressionTokens expressionTokens9 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 144));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens9, new ExpressionTokens("Head1", "5", "3-3", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+90]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+A0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+B0]");
			_ = 0;
			ExpressionTokens expressionTokens10 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 192));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens10, new ExpressionTokens("Head1", "1", "3-3", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+C0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+D0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+E0]");
			_ = 0;
			SexRotationHigh = sexRotationHigh;
			ExpressionTokens[] masturbationRotationExtra = new ExpressionTokens[2];
			ExpressionTokens expressionTokens11 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 240));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens11, new ExpressionTokens("Head1", "5", "5-1", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+F0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+100]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+110]");
			_ = 0;
			ExpressionTokens expressionTokens12 = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref expressionTokens2, 288));
			_ = 0;
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens12, new ExpressionTokens("Head1", "3", "4", mouth, blush, despise));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+120]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+130]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (Reception.Data.ExpressionTokens)+140]");
			_ = 0;
			MasturbationRotationExtra = masturbationRotationExtra;
		}
	}
}
