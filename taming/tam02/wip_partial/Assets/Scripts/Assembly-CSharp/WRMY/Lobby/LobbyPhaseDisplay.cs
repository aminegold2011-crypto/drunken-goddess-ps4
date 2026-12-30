using System;
using System.Runtime.CompilerServices;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class LobbyPhaseDisplay : MonoBehaviour
	{
		private static readonly string[] PhaseKeys = new string[3] { "lobby.phase.open", "lobby.phase.closing", "lobby.phase.after" };

		public Text phaseText;

		[Tooltip("Chapter title (ChapterTitle). Scaled down only when it is wider than its rect.")]
		public Text chapterText;

		[Header("Follow the calendar (found automatically when empty)")]
		public Text dateText;

		public Text visitText;

		public RectTransform line4;

		[Tooltip("Space between the end of the visit text and the phase (keep it small so they read as one group)")]
		public float visitGap = 15f;

		private float _lineGap;

		private float _chapterGap;

		private float _chapterRight;

		private bool _captured;

		private string _lastVisit;

		private string _lastDate;

		private int _phaseBaseSize = -1;

		private int _lastState = -2147483648;

		private int _lastLang = -2147483648;

		private string _lastChapter;

		private Transform Ref
		{
			get
			{
				Transform parent4;
				if ((object)phaseText != null)
				{
					Transform transform = phaseText.transform;
					if ((object)transform != null)
					{
						Transform parent = transform.parent;
						if (!(parent != null))
						{
							goto IL_01a4;
						}
						if ((object)phaseText != null)
						{
							Transform transform2 = phaseText.transform;
							if ((object)transform2 != null)
							{
								Transform parent2 = transform2.parent;
								if ((object)parent2 != null)
								{
									Transform parent3 = parent2.parent;
									if (!(parent3 != null))
									{
										goto IL_01a4;
									}
									if ((object)phaseText != null)
									{
										Transform transform3 = phaseText.transform;
										if ((object)transform3 != null)
										{
											parent4 = transform3.parent;
											goto IL_0175;
										}
									}
								}
							}
						}
					}
				}
				goto IL_01d7;
				IL_01a4:
				if ((object)phaseText != null)
				{
					parent4 = phaseText.transform;
					goto IL_0175;
				}
				goto IL_01d7;
				IL_01d7:
				return (Transform)(object)new NullReferenceException();
				IL_0175:
				if ((object)parent4 != null)
				{
					return parent4.parent;
				}
				goto IL_01d7;
			}
		}

		private void Awake()
		{
			LobbyUIManager lobbyUIManager = UnityEngine.Object.FindFirstObjectByType<LobbyUIManager>();
			if (lobbyUIManager != null)
			{
				if (dateText == null)
				{
					dateText = lobbyUIManager.dateText;
				}
				if (visitText == null)
				{
					visitText = lobbyUIManager.dayText;
				}
			}
			if (!(line4 == null) || !(phaseText != null))
			{
				return;
			}
			Transform transform = phaseText.transform;
			Transform parent = transform.parent;
			if (parent != null)
			{
				Transform parent2 = parent.parent;
				if (parent2 != null)
				{
					Transform parent3 = parent.parent;
					Transform transform2 = parent3.Find("Line/4");
					if ((object)transform2 != null)
					{
						bool flag = (object)transform2.GetType() != typeof(RectTransform);
						Transform transform3 = null;
						if (!flag)
						{
							transform3 = transform2;
						}
						line4 = (RectTransform)transform3;
						if ((object)transform2.GetType() != typeof(RectTransform))
						{
						}
						return;
					}
				}
			}
			line4 = null;
		}

		private unsafe float Left(RectTransform rt)
		{
			//IL_002e: Expected VT, but got Ref
			Vector3[] fourCornersArray = new Vector3[4];
			rt.GetWorldCorners(fourCornersArray);
			Transform transform = Ref;
			object obj = default;
			return transform.InverseTransformPoint((Vector3)(&obj)).x;
		}

		private unsafe float Right(RectTransform rt)
		{
			//IL_002e: Expected VT, but got Ref
			Vector3[] fourCornersArray = new Vector3[4];
			rt.GetWorldCorners(fourCornersArray);
			Transform transform = Ref;
			object obj = default;
			return transform.InverseTransformPoint((Vector3)(&obj)).x;
		}

		private float CenterX(RectTransform rt)
		{
			float num = Left(rt);
			float num2 = Right(rt);
			float num3 = num2 + num;
			return num3 * 0.5f;
		}

		private static void MoveX(RectTransform rt, float dx)
		{
			Vector2 anchoredPosition = rt.anchoredPosition;
			Vector2 anchoredPosition2 = default;
			rt.anchoredPosition = anchoredPosition2;
		}

		private void Capture()
		{
			_captured = true;
			if (!(phaseText != null))
			{
				return;
			}
			RectTransform rectTransform = phaseText.rectTransform;
			float num = Left(rectTransform);
			float preferredWidth = phaseText.preferredWidth;
			float num2 = num + num;
			if (line4 != null)
			{
				float num3 = Left(line4);
				float num4 = Right(line4);
				float num5 = num4 + num3;
				float num6 = num5 * 0.5f;
				float lineGap = num6 - num2;
				_lineGap = lineGap;
			}
			if (chapterText != null)
			{
				RectTransform rectTransform2 = chapterText.rectTransform;
				float chapterRight = Right(rectTransform2);
				_chapterRight = chapterRight;
				RectTransform rectTransform3 = chapterText.rectTransform;
				float num7 = Left(rectTransform3);
				if (line4 != null)
				{
					float num8 = CenterX(line4);
					num2 = num8;
				}
				float chapterGap = num7 - num2;
				_chapterGap = chapterGap;
			}
		}

		private unsafe void FollowCalendar()
		{
			//IL_022f: Expected VT, but got Ref
			if (!(phaseText != null))
			{
				return;
			}
			Vector2 vector = default;
			if (visitText != null)
			{
				RectTransform rectTransform = visitText.rectTransform;
				float num = Left(rectTransform);
				float preferredWidth = visitText.preferredWidth;
				RectTransform rectTransform2 = phaseText.rectTransform;
				RectTransform rectTransform3 = phaseText.rectTransform;
				float num2 = Left(rectTransform3);
				Vector2 anchoredPosition = rectTransform2.anchoredPosition;
				rectTransform2.anchoredPosition = vector;
			}
			RectTransform rectTransform4 = phaseText.rectTransform;
			float num3 = Left(rectTransform4);
			float preferredWidth2 = phaseText.preferredWidth;
			float num4 = num3 + num3;
			if (line4 != null)
			{
				float num5 = Left(line4);
				float num6 = Right(line4);
				Vector2 anchoredPosition2 = line4.anchoredPosition;
				line4.anchoredPosition = vector;
				float num7 = Left(line4);
				float num8 = Right(line4);
				float num9 = num8 + num7;
				num4 = num9 * 0.5f;
			}
			if (chapterText != null)
			{
				RectTransform rectTransform5 = chapterText.rectTransform;
				object obj = default;
				rectTransform5.localScale = (Vector3)(&obj);
				float num10 = num4 + _chapterGap;
				float num11 = _chapterRight - num10;
				if (!(10f < num11))
				{
					Vector2 sizeDelta = rectTransform5.sizeDelta;
					rectTransform5.sizeDelta = vector;
					float num12 = Left(rectTransform5);
				}
				Vector2 anchoredPosition3 = rectTransform5.anchoredPosition;
				rectTransform5.anchoredPosition = vector;
			}
		}

		private unsafe void LateUpdate()
		{
			//IL_054e: Expected VT, but got Ref
			//IL_0598: Invalid comparison between VT and Obj
			//IL_0661: Expected VT, but got Ref
			//IL_0473: Unknown result type (might be due to invalid IL or missing references)
			//IL_0478: Expected Obj, but got Unknown
			//IL_04b4: Expected I4, but got F8
			if (!_captured && phaseText != null)
			{
				Capture();
			}
			if (!(DataManager.instance != null))
			{
				return;
			}
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer == null)
			{
				return;
			}
			int num = nowPlayer._shopState;
			string[] phaseKeys = PhaseKeys;
			if (nowPlayer._shopState >= 0)
			{
				int num2 = phaseKeys.Length - 1;
				if (num > num2)
				{
					num = num2;
				}
			}
			else
			{
				num = 0;
			}
			int num3 = PlayerPrefs.GetInt("Language", 1);
			string text2;
			if (chapterText != null)
			{
				string text = chapterText.text;
				text2 = text;
			}
			else
			{
				text2 = null;
			}
			string text4;
			if (visitText != null)
			{
				string text3 = visitText.text;
				text4 = text3;
			}
			else
			{
				text4 = null;
			}
			bool flag = dateText != null;
			bool flag2 = !flag;
			string text5 = null;
			if (!flag2)
			{
				string text6 = dateText.text;
				text5 = text6;
			}
			if (num == _lastState && num3 == _lastLang && text2 == _lastChapter && text4 == _lastVisit && !(text5 != _lastDate))
			{
				return;
			}
			_lastState = num;
			_lastLang = num3;
			_lastChapter = text2;
			_lastVisit = text4;
			_lastDate = text5;
			object obj = default;
			if (phaseText != null)
			{
				if (_phaseBaseSize < 0)
				{
					int fontSize = phaseText.fontSize;
					_phaseBaseSize = fontSize;
				}
				Font currentFont = DataManager.instance.GetCurrentFont();
				if (currentFont != null)
				{
					phaseText.font = currentFont;
				}
				phaseText.horizontalOverflow = HorizontalWrapMode.Overflow;
				phaseText.fontSize = _phaseBaseSize;
				string[] phaseKeys2 = PhaseKeys;
				string text7 = LockerTexts.Get(phaseKeys2[num]);
				phaseText.text = text7;
				RectTransform rectTransform = phaseText.rectTransform;
				Rect rect = rectTransform.rect;
				Text text8 = phaseText;
				float preferredWidth = text8.preferredWidth;
				object obj2 = default;
				if ((nint)obj > 0 && System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
				{
					object obj3 = _phaseBaseSize * obj;
					double d = (double)obj3 / (double)obj2;
					double num4 = Math.Floor(d);
					bool flag3 = !(num4 < 10.0);
					int fontSize2 = (int)num4;
					if (!flag3)
					{
						fontSize2 = 10;
					}
					phaseText.fontSize = fontSize2;
				}
			}
			FollowCalendar();
			if (chapterText != null)
			{
				RectTransform rectTransform2 = chapterText.rectTransform;
				chapterText.horizontalOverflow = HorizontalWrapMode.Overflow;
				Vector3 vector = default;
				rectTransform2.localScale = (Vector3)(&vector);
				Rect rect2 = rectTransform2.rect;
				float preferredWidth2 = chapterText.preferredWidth;
				if ((nint)obj > 0 && Vector3.one > obj)
				{
					rectTransform2.localScale = (Vector3)(&vector);
				}
			}
		}

		public LobbyPhaseDisplay()
		{
			//IL_001a: Expected I4, but got I8
			//IL_0029: Expected I4, but got I8
			//IL_0038: Expected I4, but got I8
		}
	}
}
