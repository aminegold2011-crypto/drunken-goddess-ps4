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

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass25_0
	{
		public Mode mode;

		internal bool _003CFind_003Eb__0(Layout l)
		{
			//IL_0053: Expected I4, but got Obj
			//IL_0031: Expected Obj, but got I4
			if (l != null)
			{
				object obj = l.mode - mode;
				return obj == null;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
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

	private readonly List<(GameObject go, bool active)> savedActive;

	private readonly List<(RectTransform rect, Vector3 position, Vector2 sizeDelta)> savedPositions;

	private Sprite savedBackground;

	private Vector2 savedBackgroundSize;

	private bool smApplied;

	public static MassageModeUI Instance { get; private set; }

	public Mode CurrentMode { get; private set; }

	private void Awake()
	{
		Instance = this;
		Mode mode;
		if (editorPreview)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1807F5DA0");
			object obj = default;
			if (obj != null)
			{
				mode = editorPreviewMode;
				goto IL_0124;
			}
		}
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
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
		goto IL_0124;
		IL_0124:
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
		//IL_0100: Expected I4, but got Obj
		if (editorPreview)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1807F5DA0");
			object obj = default;
			if (obj != null)
			{
				return editorPreviewMode;
			}
		}
		if (!(DataManager.instance != null))
		{
			goto IL_00ec;
		}
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				if (nowPlayer.smChoice == 1)
				{
					return (Mode)nowPlayer.smChoice;
				}
				if (nowPlayer.smChoice == 2)
				{
					return (Mode)nowPlayer.smChoice;
				}
				goto IL_00ec;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (Mode)ex;
		IL_00ec:
		return Mode.Normal;
	}

	public void EnterSM(bool isS)
	{
		//IL_0019: Expected Obj, but got I4
		//IL_0022: Unknown result type (might be due to invalid IL or missing references)
		//IL_0027: Expected I4, but got Unknown
		ExitSM();
		object obj = (isS ? 1 : 0) ^ 1;
		Mode mode = (Mode)(obj + 3);
		Layout layout = Find(mode);
		if (layout != null)
		{
			Save(layout);
			smApplied = true;
			Apply(layout);
		}
	}

	public unsafe void ExitSM()
	{
		//IL_03f2: Expected Obj, but got Ref
		//IL_0138: Expected VT, but got Ref
		//IL_02da: Expected I4, but got Obj
		//IL_02da: Expected Obj, but got I
		//IL_0366: Expected I4, but got Obj
		//IL_0366: Expected Obj, but got I
		if (!smApplied)
		{
			return;
		}
		smApplied = false;
		bool flag = savedActive == null;
		MassageModeUI massageModeUI = this;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
			List<(GameObject, bool)>.Enumerator enumerator = default;
			UnityEngine.Object obj = default;
			bool active = default;
			while (enumerator.MoveNext())
			{
				if (obj != null)
				{
					if ((object)obj == null)
					{
						throw new NullReferenceException();
					}
					((GameObject)obj).SetActive(active);
				}
			}
			enumerator.Dispose();
			bool flag2 = savedPositions == null;
			massageModeUI = (MassageModeUI)(&enumerator);
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18102C920");
				List<(RectTransform, Vector3, Vector2)>.Enumerator enumerator2 = default;
				Vector2 sizeDelta = default;
				object obj2 = default;
				while (enumerator2.MoveNext())
				{
					if (obj != null)
					{
						if ((object)obj == null)
						{
							throw new NullReferenceException();
						}
						((RectTransform)obj).sizeDelta = sizeDelta;
						((Transform)obj).position = (Vector3)(&obj2);
					}
				}
				enumerator2.Dispose();
				if (!(poseBackground != null) || !(savedBackground != null))
				{
					goto IL_0253;
				}
				bool flag3 = (object)poseBackground == null;
				massageModeUI = (MassageModeUI)(object)poseBackground;
				if (!flag3)
				{
					poseBackground.sprite = savedBackground;
					bool flag4 = (object)poseBackground == null;
					massageModeUI = (MassageModeUI)(object)poseBackground;
					if (!flag4)
					{
						RectTransform rectTransform = poseBackground.rectTransform;
						bool flag5 = (object)rectTransform == null;
						massageModeUI = (MassageModeUI)(object)poseBackground;
						if (!flag5)
						{
							rectTransform.sizeDelta = sizeDelta;
							goto IL_0253;
						}
					}
				}
			}
		}
		goto IL_0378;
		IL_0253:
		massageModeUI = (MassageModeUI)(object)savedActive;
		if (savedActive != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v214 @ rcx_v5 (MassageModeUI)+1C]");
			_ = (nint)0 + (nint)1;
			((MonoBehaviour)massageModeUI).m_CancellationTokenSource = null;
			if ((nint)((MonoBehaviour)massageModeUI).m_CancellationTokenSource > 0)
			{
				Array.Clear((Array)(nint)((UnityEngine.Object)massageModeUI).m_CachedPtr, 0, (int)((MonoBehaviour)massageModeUI).m_CancellationTokenSource);
			}
			massageModeUI = (MassageModeUI)(object)savedPositions;
			if (savedPositions != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v214 @ rcx_v5 (MassageModeUI)+1C]");
				_ = (nint)0 + (nint)1;
				((MonoBehaviour)massageModeUI).m_CancellationTokenSource = null;
				if ((nint)((MonoBehaviour)massageModeUI).m_CancellationTokenSource > 0)
				{
					Array.Clear((Array)(nint)((UnityEngine.Object)massageModeUI).m_CachedPtr, 0, (int)((MonoBehaviour)massageModeUI).m_CancellationTokenSource);
				}
				savedBackground = null;
				return;
			}
		}
		goto IL_0378;
		IL_0378:
		throw new NullReferenceException();
	}

	private Layout Find(Mode mode)
	{
		_003C_003Ec__DisplayClass25_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass25_0();
		if (CS_0024_003C_003E8__locals3 != null)
		{
			CS_0024_003C_003E8__locals3.mode = mode;
			if (layouts == null)
			{
				return null;
			}
			Predicate<Layout> match = (Predicate<object>)((Layout l) =>
			{
				//IL_0053: Expected I4, but got Obj
				//IL_0031: Expected Obj, but got I4
				if (l == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				object obj = l.mode - CS_0024_003C_003E8__locals3.mode;
				return obj == null;
			});
			return Array.Find(layouts, match);
		}
		return (Layout)(object)new NullReferenceException();
	}

	private unsafe void Save(Layout layout)
	{
		//IL_0068: Expected Obj, but got I
		//IL_00fc: Expected Obj, but got I4
		//IL_0105: Expected Obj, but got I4
		//IL_00e0: Expected Obj, but got I
		//IL_01c5: Expected VT, but got I4
		//IL_01e1: Expected Obj, but got I4
		//IL_01ea: Expected Obj, but got I4
		//IL_019d: Unknown result type (might be due to invalid IL or missing references)
		//IL_01a2: Expected Obj, but got Unknown
		//IL_02f5: Expected Obj, but got I4
		//IL_021e: Expected VT, but got Obj
		//IL_02a3: Unknown result type (might be due to invalid IL or missing references)
		//IL_02a8: Expected Obj, but got Unknown
		//IL_02b0: Expected Obj, but got VT
		//IL_0185: Expected Obj, but got Ref
		//IL_0180: Expected native int or pointer, but got Obj
		//IL_018e: Expected VT, but got I4
		//IL_0236: Expected VT, but got Obj
		//IL_0281: Expected Obj, but got Ref
		//IL_027c: Expected native int or pointer, but got Obj
		//IL_028a: Expected VT, but got I4
		//IL_0293: Expected VT, but got I4
		//IL_03bf: Unknown result type (might be due to invalid IL or missing references)
		//IL_03c4: Expected Obj, but got Unknown
		//IL_0386: Expected VT, but got Ref
		//IL_039a: Expected VT, but got Ref
		//IL_03a4: Expected VT, but got I4
		//IL_03ae: Expected VT, but got I4
		List<(GameObject, bool)> list = savedActive;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<System.ValueTuple`2<UnityEngine.GameObject, System.Boolean>>)+1C]");
		_ = (nint)0 + (nint)1;
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<System.ValueTuple`2<UnityEngine.GameObject, System.Boolean>>)+18]");
		if ((nint)0 > (nint)0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<System.ValueTuple`2<UnityEngine.GameObject, System.Boolean>>)+10]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<System.ValueTuple`2<UnityEngine.GameObject, System.Boolean>>)+18]");
			Array.Clear((Array)num, 0, 0);
		}
		List<(RectTransform, Vector3, Vector2)> list2 = savedPositions;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rcx_v9 (System.Collections.Generic.List`1<System.ValueTuple`3<UnityEngine.RectTransform, UnityEngine.Vector3, UnityEngine.Vector2>>)+1C]");
		_ = (nint)0 + (nint)1;
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rcx_v9 (System.Collections.Generic.List`1<System.ValueTuple`3<UnityEngine.RectTransform, UnityEngine.Vector3, UnityEngine.Vector2>>)+18]");
		if ((nint)0 > (nint)0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rcx_v9 (System.Collections.Generic.List`1<System.ValueTuple`3<UnityEngine.RectTransform, UnityEngine.Vector3, UnityEngine.Vector2>>)+10]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rcx_v9 (System.Collections.Generic.List`1<System.ValueTuple`3<UnityEngine.RectTransform, UnityEngine.Vector3, UnityEngine.Vector2>>)+18]");
			Array.Clear((Array)num2, 0, 0);
		}
		GameObject[] show = layout.show;
		object obj = 0;
		object obj2 = 0;
		(GameObject, bool) tuple2 = default;
		(GameObject, bool) tuple = default;
		while ((nint)obj2 < show.Length)
		{
			if (show[obj] != null)
			{
				bool activeSelf = show[obj].activeSelf;
				tuple = (show[obj], activeSelf);
				System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)savedActive, ((GameObject)(&tuple2), false));
				tuple = ((GameObject, bool))0;
			}
			obj++;
			obj2 = obj;
		}
		GameObject[] hide = layout.hide;
		(GameObject, bool) tuple3 = ((GameObject, bool))0;
		(GameObject, bool) tuple4 = tuple;
		Transform transform = (Transform)(object)savedActive;
		object obj3 = 0;
		object obj4 = 0;
		while ((nint)obj4 < hide.Length)
		{
			bool flag = hide[obj3] != null;
			bool flag2 = !flag;
			(GameObject, bool) tuple5 = ((GameObject, bool))transform;
			if (!flag2)
			{
				tuple5 = ((GameObject, bool))savedActive;
				bool activeSelf2 = hide[obj3].activeSelf;
				tuple4 = (hide[obj3], activeSelf2);
				System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)savedActive, ((GameObject)(&tuple3), false));
				tuple3 = ((GameObject, bool))0;
				tuple4 = ((GameObject, bool))0;
			}
			obj3++;
			transform = (Transform)tuple5;
			obj4 = obj3;
		}
		if (layout.moves != null)
		{
			Move[] moves = layout.moves;
			object obj5 = 0;
			float num3 = default;
			(object, Vector3, Vector2) tuple7 = default;
			while ((nint)obj5 < moves.Length)
			{
				Move move = moves[obj5];
				if (move.target != null)
				{
					Vector3 position = move.target.position;
					Vector2 sizeDelta = move.target.sizeDelta;
					(object, Vector3, Vector2) tuple6 = (move.target, (Vector3)(&num3), sizeDelta);
					savedPositions.Add(((RectTransform, Vector3, Vector2))(&tuple7));
					tuple7 = ((object, Vector3, Vector2))0;
					tuple6 = ((object, Vector3, Vector2))0;
				}
				obj5++;
			}
		}
		if (layout.poseBackground != null && poseBackground != null)
		{
			Image image = poseBackground;
			savedBackground = image.sprite;
			RectTransform rectTransform = poseBackground.rectTransform;
			Vector2 sizeDelta2 = rectTransform.sizeDelta;
			savedBackgroundSize = sizeDelta2;
		}
	}

	private unsafe static void ApplyMove(Move move)
	{
		//IL_0174: Expected VT, but got Ref
		//IL_017e: Expected F4, but got VT
		float x = default;
		if (move.matchSize)
		{
			Vector3 lossyScale = move.marker.lossyScale;
			Transform parent = move.target.parent;
			float num;
			if (parent != null)
			{
				Transform parent2 = move.target.parent;
				num = parent2.lossyScale.x;
			}
			else
			{
				num = (float)Vector3.one;
			}
			Rect rect = move.marker.rect;
			float num2 = num * move.target.localScale.x;
			object obj = default;
			float num3 = lossyScale.x * (float)obj;
			bool flag = !(0.0001f < num2);
			float num4 = 0.0001f;
			if (!flag)
			{
				num4 = num2;
			}
			float size = num3 / num4;
			object obj2 = default;
			float num5 = (float)obj2 * move.target.localScale.y;
			bool flag2 = !(0.0001f < num5);
			float num6 = 0.0001f;
			if (!flag2)
			{
				num6 = num5;
			}
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, size);
			object obj4 = default;
			object obj3 = obj4 * obj;
			float size2 = (float)obj3 / num6;
			move.target.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, size2);
			x = lossyScale.x;
		}
		Vector3 position = move.marker.position;
		move.target.position = (Vector3)(&x);
	}

	private void Apply(Layout layout)
	{
		//IL_001b: Expected Obj, but got I4
		//IL_0024: Expected Obj, but got I4
		//IL_00ab: Expected Obj, but got I4
		//IL_00b4: Expected Obj, but got I4
		//IL_0083: Unknown result type (might be due to invalid IL or missing references)
		//IL_0088: Expected Obj, but got Unknown
		//IL_017e: Expected Obj, but got I4
		//IL_0134: Unknown result type (might be due to invalid IL or missing references)
		//IL_0139: Expected Obj, but got Unknown
		//IL_0212: Unknown result type (might be due to invalid IL or missing references)
		//IL_0217: Expected Obj, but got Unknown
		if (layout == null)
		{
			return;
		}
		GameObject[] hide = layout.hide;
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj2 < hide.Length)
		{
			if (hide[obj] != null)
			{
				hide[obj].SetActive(value: false);
			}
			obj++;
			obj2 = obj;
		}
		GameObject[] show = layout.show;
		object obj3 = 0;
		object obj4 = 0;
		while ((nint)obj4 < show.Length)
		{
			if (show[obj3] != null)
			{
				show[obj3].SetActive(value: true);
			}
			obj3++;
			obj4 = obj3;
		}
		if (layout.moves != null)
		{
			Move[] moves = layout.moves;
			object obj5 = 0;
			while ((nint)obj5 < moves.Length)
			{
				Move move = moves[obj5];
				if (move.target != null && move.marker != null)
				{
					ApplyMove(move);
				}
				obj5++;
			}
		}
		if (layout.poseBackground != null && poseBackground != null)
		{
			poseBackground.sprite = layout.poseBackground;
			poseBackground.SetNativeSize();
		}
	}

	public MassageModeUI()
	{
		List<(GameObject, bool)> list = new List<(GameObject, bool)>();
		savedActive = list;
		savedPositions = new List<(RectTransform, Vector3, Vector2)>();
	}
}
