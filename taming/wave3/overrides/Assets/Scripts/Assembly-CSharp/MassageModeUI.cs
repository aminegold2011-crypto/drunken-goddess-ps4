using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp IL for MassageModeUI
// (ilspycmd -il dump: Awake RVA 0x70a30, OnDestroy 0x70ba8, ResolveMode 0x70bfc,
// EnterSM 0x70d54, ExitSM 0x70dd8, Find 0x7122c, Save 0x712d4, ApplyMove 0x717d4,
// Apply 0x71a20, .ctor 0x71d3c; ILSpy 11.3.0.10298 decompilation).
// Nested Layout/Move data classes, Mode values, serialized fields, and the
// show/hide/move/background application flow follow the recovered IL.
//
// HYPOTHESIS ledger (Cpp2IL lift losses):
//  - Editor preview guard: both Awake and ResolveMode call an unresolved method
//    token @1807F5DA0 while editorPreview is true and accept the preview mode
//    when its result is non-null/true. Reconstructed as Application.isEditor
//    (the tooltip says "Editor only ... when entering play").
//  - ResolveMode: smChoice==1/2 are returned as (Mode)smChoice (SRoute/MRoute),
//    any other value (or null DataManager/nowPlayer) falls back to Normal.
//  - ExitSM: foreach restores savedActive entries then savedPositions entries;
//    the lifted "List.Clear" sequences appear as unmanaged stfld/Array.Clear
//    pairs; restored as savedActive.Clear(), savedPositions.Clear(),
//    savedBackground = null. The background size restore uses the
//    savedBackgroundSize field (lifted as an unassigned Vector2 local).
//  - Save: lifted List<T>.Clear and List<T>.Add appear as unmanaged memory
//    loads + ValueTuple constructors; restored as savedActive/savedPositions
//    Clear/Add of (go, activeSelf) and (target, position, sizeDelta).
//    poseBackground.sprite uses the recovered Image sprite getter (the lift
//    read Image::m_Sprite directly).
//  - Find: lambda equality was lifted as (l.mode - mode) == null; restored as
//    l.mode == mode with the recovered layouts==null guard.
//  - ApplyMove: three spilled scalar locals were never stored by the lift
//    (markerRect.width, markerRect.height, parentScale.y). Restored as
//    markerScale * markerRect.width/height divided by clamped
//    (parentScale * target.localScale), then position = marker.position;
//    Vector3.oneVector is Vector3.one.
//  - EnterSM: mode = isS ? Mode.S1 : Mode.M1 follows from the lifted
//    ((isS ? 1 : 0) ^ 1) + 3 arithmetic.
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

	private readonly List<(GameObject go, bool active)> savedActive = new List<(GameObject go, bool active)>();

	private readonly List<(RectTransform rect, Vector3 position, Vector2 sizeDelta)> savedPositions = new List<(RectTransform rect, Vector3 position, Vector2 sizeDelta)>();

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
			else if (nowPlayer.smChoice == 2)
			{
				mode = Mode.MRoute;
			}
			else
			{
				mode = Mode.Normal;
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
			if (nowPlayer != null)
			{
				if (nowPlayer.smChoice == 1)
				{
					return (Mode)nowPlayer.smChoice;
				}
				if (nowPlayer.smChoice == 2)
				{
					return (Mode)nowPlayer.smChoice;
				}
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
		foreach ((GameObject go, bool active) in savedActive)
		{
			if (go != null)
			{
				go.SetActive(active);
			}
		}
		foreach ((RectTransform rect, Vector3 position, Vector2 sizeDelta) in savedPositions)
		{
			if (rect != null)
			{
				rect.sizeDelta = sizeDelta;
				rect.position = position;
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
		return Array.Find(layouts, (Layout l) => l.mode == mode);
	}

	private void Save(Layout layout)
	{
		savedActive.Clear();
		savedPositions.Clear();
		foreach (GameObject go in layout.show)
		{
			if (go != null)
			{
				savedActive.Add((go, go.activeSelf));
			}
		}
		foreach (GameObject go in layout.hide)
		{
			if (go != null)
			{
				savedActive.Add((go, go.activeSelf));
			}
		}
		if (layout.moves != null)
		{
			foreach (Move move in layout.moves)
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
			Vector3 markerScale = move.marker.lossyScale;
			Transform parent = move.target.parent;
			Vector3 parentScale = ((parent != null) ? move.target.parent.lossyScale : Vector3.one);
			Rect markerRect = move.marker.rect;
			Vector3 targetScale = move.target.localScale;
			float denomX = parentScale.x * targetScale.x;
			float width = markerScale.x * markerRect.width;
			float safeX = ((0.0001f < denomX) ? denomX : 0.0001f);
			float newWidth = width / safeX;
			Vector3 targetScale2 = move.target.localScale;
			float denomY = parentScale.y * targetScale2.y;
			float height = markerScale.y * markerRect.height;
			float safeY = ((0.0001f < denomY) ? denomY : 0.0001f);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, newWidth);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, height / safeY);
		}
		move.target.position = move.marker.position;
	}

	private void Apply(Layout layout)
	{
		if (layout == null)
		{
			return;
		}
		foreach (GameObject go in layout.hide)
		{
			if (go != null)
			{
				go.SetActive(false);
			}
		}
		foreach (GameObject go in layout.show)
		{
			if (go != null)
			{
				go.SetActive(true);
			}
		}
		if (layout.moves != null)
		{
			foreach (Move move in layout.moves)
			{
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
