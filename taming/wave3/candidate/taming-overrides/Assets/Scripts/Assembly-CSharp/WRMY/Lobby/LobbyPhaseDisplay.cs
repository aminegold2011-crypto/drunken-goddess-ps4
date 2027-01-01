using System;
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

		private int _lastState = int.MinValue;

		private int _lastLang = int.MinValue;

		private string _lastChapter;

		private Transform Ref
		{
			get
			{
				return phaseText.transform.parent.parent;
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
			if (parent == null)
			{
				line4 = null;
				return;
			}
			Transform parent2 = parent.parent;
			if (parent2 == null)
			{
				line4 = null;
				return;
			}
			line4 = parent2.Find("Line/4") as RectTransform;
		}

		private float Left(RectTransform rt)
		{
			Vector3[] fourCornersArray = new Vector3[4];
			rt.GetWorldCorners(fourCornersArray);
			return Ref.InverseTransformPoint(fourCornersArray[0]).x;
		}

		private float Right(RectTransform rt)
		{
			Vector3[] fourCornersArray = new Vector3[4];
			rt.GetWorldCorners(fourCornersArray);
			return Ref.InverseTransformPoint(fourCornersArray[2]).x;
		}

		private float CenterX(RectTransform rt)
		{
			float num = Left(rt);
			float num2 = Right(rt);
			return (num2 + num) * 0.5f;
		}

		private static void MoveX(RectTransform rt, float dx)
		{
			Vector2 anchoredPosition = rt.anchoredPosition;
			rt.anchoredPosition = new Vector2(anchoredPosition.x + dx, anchoredPosition.y);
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
			float num2 = num + preferredWidth;
			if (line4 != null)
			{
				float num3 = Left(line4);
				float num4 = Right(line4);
				float num5 = num4 + num3;
				float num6 = num5 * 0.5f;
				_lineGap = num6 - num2;
			}
			if (chapterText != null)
			{
				RectTransform rectTransform2 = chapterText.rectTransform;
				_chapterRight = Right(rectTransform2);
				RectTransform rectTransform3 = chapterText.rectTransform;
				float num7 = Left(rectTransform3);
				if (line4 != null)
				{
					num2 = CenterX(line4);
				}
				_chapterGap = num7 - num2;
			}
		}

		private void FollowCalendar()
		{
			if (!(phaseText != null))
			{
				return;
			}
			if (visitText != null)
			{
				RectTransform rectTransform = visitText.rectTransform;
				float num = Left(rectTransform);
				float preferredWidth = visitText.preferredWidth;
				RectTransform rectTransform2 = phaseText.rectTransform;
				RectTransform rectTransform3 = phaseText.rectTransform;
				float num2 = Left(rectTransform3);
				Vector2 anchoredPosition = rectTransform2.anchoredPosition;
				float dx = num + preferredWidth + visitGap - num2;
				rectTransform2.anchoredPosition = new Vector2(anchoredPosition.x + dx, anchoredPosition.y);
			}
			RectTransform rectTransform4 = phaseText.rectTransform;
			float num3 = Left(rectTransform4);
			float preferredWidth2 = phaseText.preferredWidth;
			float num4 = num3 + preferredWidth2;
			if (line4 != null)
			{
				float num5 = Left(line4);
				float num6 = Right(line4);
				Vector2 anchoredPosition2 = line4.anchoredPosition;
				float dx2 = num4 + _lineGap - (num5 + num6) * 0.5f;
				line4.anchoredPosition = new Vector2(anchoredPosition2.x + dx2, anchoredPosition2.y);
				float num7 = Left(line4);
				float num8 = Right(line4);
				float num9 = num8 + num7;
				num4 = num9 * 0.5f;
			}
			if (chapterText != null)
			{
				RectTransform rectTransform5 = chapterText.rectTransform;
				rectTransform5.localScale = Vector3.one;
				float num10 = num4 + _chapterGap;
				float num11 = _chapterRight - num10;
				Vector2 sizeDelta = rectTransform5.sizeDelta;
				if (num11 < 10f)
				{
					num11 = 10f;
				}
				rectTransform5.sizeDelta = new Vector2(num11, sizeDelta.y);
				float num12 = Left(rectTransform5);
				Vector2 anchoredPosition3 = rectTransform5.anchoredPosition;
				rectTransform5.anchoredPosition = new Vector2(anchoredPosition3.x + (num10 - num12), anchoredPosition3.y);
			}
		}

		private void LateUpdate()
		{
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
			if (nowPlayer == null)
			{
				return;
			}
			int num = nowPlayer._shopState;
			int num2 = PhaseKeys.Length - 1;
			if (num < 0)
			{
				num = 0;
			}
			else if (num > num2)
			{
				num = num2;
			}
			int num3 = PlayerPrefs.GetInt("Language", 1);
			string text2 = ((chapterText != null) ? chapterText.text : null);
			string text4 = ((visitText != null) ? visitText.text : null);
			string text5 = ((dateText != null) ? dateText.text : null);
			if (num == _lastState && num3 == _lastLang && text2 == _lastChapter && text4 == _lastVisit && text5 == _lastDate)
			{
				return;
			}
			_lastState = num;
			_lastLang = num3;
			_lastChapter = text2;
			_lastVisit = text4;
			_lastDate = text5;
			if (phaseText != null)
			{
				if (_phaseBaseSize < 0)
				{
					_phaseBaseSize = phaseText.fontSize;
				}
				Font currentFont = DataManager.instance.GetCurrentFont();
				if (currentFont != null)
				{
					phaseText.font = currentFont;
				}
				phaseText.horizontalOverflow = HorizontalWrapMode.Overflow;
				phaseText.fontSize = _phaseBaseSize;
				phaseText.text = LockerTexts.Get(PhaseKeys[num]);
				RectTransform rectTransform = phaseText.rectTransform;
				Rect rect = rectTransform.rect;
				float preferredWidth = phaseText.preferredWidth;
				if (rect.width > 0f && preferredWidth > rect.width)
				{
					double num4 = Math.Floor((double)(_phaseBaseSize * rect.width) / (double)preferredWidth);
					int fontSize = ((num4 < 10.0) ? 10 : ((int)num4));
					phaseText.fontSize = fontSize;
				}
			}
			FollowCalendar();
			if (chapterText != null)
			{
				RectTransform rectTransform2 = chapterText.rectTransform;
				chapterText.horizontalOverflow = HorizontalWrapMode.Overflow;
				rectTransform2.localScale = Vector3.one;
				Rect rect2 = rectTransform2.rect;
				float preferredWidth2 = chapterText.preferredWidth;
				if (rect2.width > 0f && preferredWidth2 > rect2.width)
				{
					rectTransform2.localScale = new Vector3(rect2.width / preferredWidth2, 1f, 1f);
				}
			}
		}

		public LobbyPhaseDisplay()
		{
		}
	}
}
