using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class MassageModeUI : MonoBehaviour
{
	public enum Mode
	{
		Normal = 0,
		SRoute = 1,
		MRoute = 2,
		S1 = 3,
		M1 = 4
	}

	[Serializable]
	public class Layout
	{
		public Mode mode;

		[Tooltip("Turned on in this mode")]
		public GameObject[] show;

		[Tooltip("Turned off in this mode")]
		public GameObject[] hide;

		[Tooltip("Pose UI background sprite in this mode (empty = keep). Native size is applied")]
		public Sprite poseBackground;

		[Tooltip("Objects moved in this mode: each goes to its marker's position")]
		public Move[] moves;
	}

	[Serializable]
	public class Move
	{
		public RectTransform target;

		public RectTransform marker;

		[Tooltip("Also take the marker's size (on screen)")]
		public bool matchSize;
	}

	[Tooltip("PoseUI background image (PoseUI/BG)")]
	[SerializeField]
	private Image poseBackground;

	[SerializeField]
	private Layout[] layouts;

	[Header("Debug")]
	[Tooltip("Editor only: ignore the save and use Editor Preview Mode when entering play (S1 / M1 here = route layout only)")]
	[SerializeField]
	private bool editorPreview;

	[SerializeField]
	private Mode editorPreviewMode = Mode.SRoute;

	private readonly List<(GameObject go, bool active)> savedActive = new List<(GameObject, bool)>();

	private readonly List<(RectTransform rect, Vector3 position, Vector2 sizeDelta)> savedPositions = new List<(RectTransform, Vector3, Vector2)>();

	private Sprite savedBackground;

	private Vector2 savedBackgroundSize;

	private bool smApplied;

	public static MassageModeUI Instance { get; private set; }

	public Mode CurrentMode { get; private set; }

	private void Awake()
	{
		Instance = this;
		Mode mode;
		if (editorPreview && Application.isEditor)
		{
			mode = editorPreviewMode;
		}
		else if (DataManager.instance != null)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer.smChoice == 1)
			{
				mode = (Mode)nowPlayer.smChoice;
			}
			else
			{
				bool flag = nowPlayer.smChoice != 2;
				mode = Mode.Normal;
				if (!flag)
				{
					mode = Mode.MRoute;
				}
			}
		}
		else
		{
			mode = Mode.Normal;
		}
		CurrentMode = mode;
		Layout layout = Find(mode);
		Apply(layout);
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private Mode ResolveMode()
	{
		if (editorPreview && Application.isEditor)
		{
			return editorPreviewMode;
		}
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer.smChoice == 1)
			{
				return (Mode)nowPlayer.smChoice;
			}
			if (nowPlayer.smChoice == 2)
			{
				return (Mode)nowPlayer.smChoice;
			}
		}
		return Mode.Normal;
	}

	public void EnterSM(bool isS)
	{
		ExitSM();
		Mode mode = (isS ? Mode.S1 : Mode.M1);
		Layout layout = Find(mode);
		if (layout != null)
		{
			Save(layout);
			smApplied = true;
			Apply(layout);
		}
	}

	public void ExitSM()
	{
		if (!smApplied)
		{
			return;
		}
		smApplied = false;
		foreach (var item in savedActive)
		{
			GameObject go = item.go;
			if (go != null)
			{
				go.SetActive(item.active);
			}
		}
		foreach (var item2 in savedPositions)
		{
			RectTransform rect = item2.rect;
			if (rect != null)
			{
				rect.sizeDelta = item2.sizeDelta;
				rect.position = item2.position;
			}
		}
		if (poseBackground != null && savedBackground != null)
		{
			poseBackground.sprite = savedBackground;
			poseBackground.rectTransform.sizeDelta = savedBackgroundSize;
		}
		savedActive.Clear();
		savedPositions.Clear();
		savedBackground = null;
	}

	private Layout Find(Mode mode)
	{
		if (layouts == null)
		{
			return null;
		}
		return Array.Find(layouts, (Layout l) => l != null && l.mode == mode);
	}

	private void Save(Layout layout)
	{
		savedActive.Clear();
		savedPositions.Clear();
		foreach (GameObject item in layout.show)
		{
			if (item != null)
			{
				savedActive.Add((item, item.activeSelf));
			}
		}
		foreach (GameObject item2 in layout.hide)
		{
			if (item2 != null)
			{
				savedActive.Add((item2, item2.activeSelf));
			}
		}
		if (layout.moves != null)
		{
			Move[] moves = layout.moves;
			foreach (Move move in moves)
			{
				if (move.target != null)
				{
					savedPositions.Add((move.target, move.target.position, move.target.sizeDelta));
				}
			}
		}
		if (layout.poseBackground != null && poseBackground != null)
		{
			savedBackground = poseBackground.sprite;
			savedBackgroundSize = poseBackground.rectTransform.sizeDelta;
		}
	}

	private static void ApplyMove(Move move)
	{
		if (move.matchSize)
		{
			Vector3 lossyScale = move.marker.lossyScale;
			Vector3 parentScale = ((move.target.parent != null) ? move.target.parent.lossyScale : Vector3.one);
			Rect rect = move.marker.rect;
			float num = parentScale.x * move.target.localScale.x;
			float size = lossyScale.x * rect.width / Mathf.Max(0.0001f, num);
			float num2 = parentScale.y * move.target.localScale.y;
			float size2 = lossyScale.y * rect.height / Mathf.Max(0.0001f, num2);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, size);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, size2);
		}
		move.target.position = move.marker.position;
	}

	private void Apply(Layout layout)
	{
		if (layout == null)
		{
			return;
		}
		GameObject[] hide = layout.hide;
		for (int i = 0; i < hide.Length; i++)
		{
			if (hide[i] != null)
			{
				hide[i].SetActive(false);
			}
		}
		GameObject[] show = layout.show;
		for (int j = 0; j < show.Length; j++)
		{
			if (show[j] != null)
			{
				show[j].SetActive(true);
			}
		}
		if (layout.moves != null)
		{
			Move[] moves = layout.moves;
			for (int k = 0; k < moves.Length; k++)
			{
				Move move = moves[k];
				if (move.target != null && move.marker != null)
				{
					ApplyMove(move);
				}
			}
		}
		if (layout.poseBackground != null && poseBackground != null)
		{
			poseBackground.sprite = layout.poseBackground;
			poseBackground.SetNativeSize();
		}
	}
}
