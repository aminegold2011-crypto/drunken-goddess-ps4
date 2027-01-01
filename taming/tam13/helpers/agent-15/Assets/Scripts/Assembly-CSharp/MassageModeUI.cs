using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// tam13 helper override (agent-15). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   MassageModeUI::Awake, OnDestroy, ResolveMode, EnterSM, ExitSM, Find, Save, ApplyMove, Apply, .ctor;
//   nested Layout/Move/Mode declarations preserved from the lifted metadata.
// Awake assigns Instance and applies the layout for ResolveMode(). ResolveMode honours
// editorPreview/editorPreviewMode when running in the editor, otherwise maps
// PlayerData.smChoice 1 .. SRoute and 2 .. MRoute (everything else Normal). EnterSM exits any
// previous SM layout, saves the current state, and applies the S1 (isS) or M1 layout. ExitSM
// restores saved active flags/positions/background and clears the saved lists. Find scans
// layouts for a matching Mode; Save records show/hide active states, move target
// position/sizeDelta, and the pose background sprite/size; Apply toggles hide then show,
// applies moves, and swaps the pose background sprite with native size.
// HYPOTHESIS: the unresolved native application check at 0x1807F5DA0 in Awake/ResolveMode is
// UnityEngine.Application.isEditor (Tooltip: "Editor only ... when entering play"). The lifted
// lost operands in ApplyMove are restored to the standard RectTransform world-size fit:
// marker.rect.width/height * marker.lossyScale / max(parent ? parent.lossyScale * target.localScale : 1f, 0.0001f),
// applied via SetSizeWithCurrentAnchors (Horizontal/Vertical); the marker position is copied
// to move.target.position afterwards. The tuple list additions use normal List.Add; the
// ExitSM list clears are List.Clear(); the Unity fake-null/NullReferenceException artifacts
// and dead lifted branches are omitted.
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
		CurrentMode = ResolveMode();
		Layout layout = Find(CurrentMode);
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
		if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
		{
			int smChoice = DataManager.instance.nowPlayer.smChoice;
			if (smChoice == 1)
			{
				return Mode.SRoute;
			}
			if (smChoice == 2)
			{
				return Mode.MRoute;
			}
		}
		return Mode.Normal;
	}

	public void EnterSM(bool isS)
	{
		ExitSM();
		Layout layout = Find(isS ? Mode.S1 : Mode.M1);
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
			if (item.go != null)
			{
				item.go.SetActive(item.active);
			}
		}
		foreach (var savedPosition in savedPositions)
		{
			if (savedPosition.rect != null)
			{
				savedPosition.rect.sizeDelta = savedPosition.sizeDelta;
				savedPosition.rect.position = savedPosition.position;
			}
		}
		if (poseBackground != null && savedBackground != null)
		{
			poseBackground.sprite = savedBackground;
			if (poseBackground.rectTransform != null)
			{
				poseBackground.rectTransform.sizeDelta = savedBackgroundSize;
			}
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
		if (layout.show != null)
		{
			for (int i = 0; i < layout.show.Length; i++)
			{
				GameObject go = layout.show[i];
				if (go != null)
				{
					savedActive.Add((go, go.activeSelf));
				}
			}
		}
		if (layout.hide != null)
		{
			for (int j = 0; j < layout.hide.Length; j++)
			{
				GameObject go2 = layout.hide[j];
				if (go2 != null)
				{
					savedActive.Add((go2, go2.activeSelf));
				}
			}
		}
		if (layout.moves != null)
		{
			for (int k = 0; k < layout.moves.Length; k++)
			{
				Move move = layout.moves[k];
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
			Rect markerRect = move.marker.rect;
			float parentScaleX = ((move.target.parent != null) ? move.target.parent.lossyScale.x : 1f);
			float parentScaleY = ((move.target.parent != null) ? move.target.parent.lossyScale.y : 1f);
			float targetScaleX = Mathf.Max(parentScaleX * move.target.localScale.x, 0.0001f);
			float targetScaleY = Mathf.Max(parentScaleY * move.target.localScale.y, 0.0001f);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, markerRect.width * markerScale.x / targetScaleX);
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, markerRect.height * markerScale.y / targetScaleY);
		}
		move.target.position = move.marker.position;
	}

	private void Apply(Layout layout)
	{
		if (layout == null)
		{
			return;
		}
		if (layout.hide != null)
		{
			for (int i = 0; i < layout.hide.Length; i++)
			{
				if (layout.hide[i] != null)
				{
					layout.hide[i].SetActive(false);
				}
			}
		}
		if (layout.show != null)
		{
			for (int j = 0; j < layout.show.Length; j++)
			{
				if (layout.show[j] != null)
				{
					layout.show[j].SetActive(true);
				}
			}
		}
		if (layout.moves != null)
		{
			for (int k = 0; k < layout.moves.Length; k++)
			{
				Move move = layout.moves[k];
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
