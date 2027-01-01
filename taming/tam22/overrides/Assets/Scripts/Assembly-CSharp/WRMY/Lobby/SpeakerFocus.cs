using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll
	// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation, DLL sha256
	// 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9):
	//   SetNudge 0x19af50, SetZoom 0x19b01c, GetZoom 0x19b148, Register 0x19b198,
	//   OnSceneLoaded 0x19b1f0, OnEnable 0x19b378, OnDisable 0x19b3ac,
	//   OnSpeaker 0x19b3e0, OnDestroy 0x19b44c, LateUpdate 0x19b55c,
	//   Target 0x19be0c, PlayerCastFocused 0x19bf78, SpeakerCast 0x19bfc4,
	//   GetActor 0x19c0a0, Apply 0x19c87c, LoadNames 0x19cb28,
	//   .ctor 0x19ce0c, .cctor 0x19ce7c, Actor..ctor 0x22c4e8.
	//
	// HYPOTHESIS notes (Cpp2IL lost operands at these sites):
	//   - Apply: the native lift dropped every float/vector arithmetic
	//     instruction (the Color/Vector3/Vector2 operands are read from stack
	//     slots/locals that were never written and were replaced by default
	//     placeholders), but kept the method skeleton, the three inlined
	//     Mathf.Clamp01 0..1 bounds tests on focus, the field accesses
	//     (graphics, baseColors, rect, baseScale, basePos, stageOffset,
	//     stageScale), the Zooms/Nudges TryGetValue lookups, the a.rect.rect
	//     read and the setters (Graphic.color, localScale, anchoredPosition).
	//     Reconstructed from the serialized field tooltips and field names:
	//       * brightness = Mathf.Lerp(dimBrightness, 1f, focus), multiplied
	//         into rgb with alpha untouched: matches "Brightness of characters
	//         who are not speaking (1 = unchanged)" (Range 0..1).
	//       * scale = a.stageScale * Mathf.Lerp(dimScale, 1f, focus) * zoom,
	//         applied to a.baseScale; zoom comes from Zooms (default 1f) and
	//         stageScale is written by LateUpdate from the ChatStage layout.
	//       * position = a.basePos + a.stageOffset + nudge * focus, with
	//         y += Mathf.Lerp(dimOffsetY, 0f, focus); nudge comes from Nudges
	//         (default zero). The a.rect.rect read had its only use lost in
	//         lifting and is not reconstructed.
	//     The three clamp sites line up one-to-one with the three Lerp calls.
	//   - SetNudge: the lifted math is Vector2.sqrMagnitude compared against
	//     ldc.r4 9.9999994E-11f (< removes from Nudges, else sets the entry).
	//   - SetZoom: the lifted code is an inlined Mathf.Approximately(zoom, 1f)
	//     (1f - zoom vs Max(Max(zoom,1f)*1E-6f, Mathf.Epsilon*8f)).
	//   - Register: lifted as UnityAction<Scene,LoadSceneMode> handler =
	//     OnSceneLoaded; SceneManager.sceneLoaded -= handler;
	//     SceneManager.sceneLoaded += OnSceneLoaded; (two delegate ctors).
	//   - OnSceneLoaded: the missing Scene equality helper (@181B8AB00) is
	//     Scene.op_Equality(scene2, scene); reproduced as !(scene2 == scene).
	//   - LateUpdate: the two missing ChatStage.Active getter calls
	//     (@1804CDF20) are reproduced as ChatStage.Active || ChatStage.Preview
	//     guards; Transform.GetEnumerator() is the non-generic foreach.
	//   - Target: the lifted (value == playerCast) ? playerCast : value
	//     ternary is preserved verbatim.
	//   - SpeakerCast: the lifted NullReferenceException "returns" at the
	//     null-speaker / null-dictionary sites are Cpp2IL artifacts for
	//     `return null`.
	//   - GetActor: the min/max bottomY/topY stores were replaced by
	//     "Unmanaged memory load" placeholders in the IL; reproduced as the
	//     y-range update. A stale actor with a null graphic entry triggers
	//     Apply(actor, 1f), removal from _actors, and a rebuild from child.
	public class SpeakerFocus : MonoBehaviour
	{
		private class Actor
		{
			public RectTransform rect;

			public Vector3 baseScale;

			public Vector2 basePos;

			public float bottomY;

			public float topY;

			public Graphic[] graphics;

			public Color[] baseColors;

			public float focus = 1f;

			public bool wasActive;

			public Vector2 stageOffset;

			public float stageScale = 1f;
		}

		public bool useFocus = true;

		public static bool Suspended;

		[Tooltip("Brightness of characters who are not speaking (1 = unchanged)")]
		[Range(0f, 1f)]
		public float dimBrightness = 0.6f;

		[Tooltip("Scale of characters who are not speaking")]
		public float dimScale = 0.97f;

		[Tooltip("Extra vertical move of characters who are not speaking (canvas units, minus = down)")]
		public float dimOffsetY;

		[Tooltip("Seconds for the change")]
		public float duration = 0.2f;

		[Tooltip("Cast name of the player (on \"me\" lines everyone else steps back)")]
		public string playerCast = "Player";

		private const string NamesFile = "Localization/SpeakerNames";

		private readonly Dictionary<Transform, Actor> _actors = new Dictionary<Transform, Actor>();

		private static readonly Dictionary<Transform, Vector2> Nudges = new Dictionary<Transform, Vector2>();

		private static readonly Dictionary<Transform, float> Zooms = new Dictionary<Transform, float>();

		private Dictionary<string, string> _nameToCast;

		private string _speaker;

		public static void SetNudge(Transform character, Vector2 offset)
		{
			if (offset.sqrMagnitude < 1E-10f)
			{
				Nudges.Remove(character);
			}
			else
			{
				Nudges[character] = offset;
			}
		}

		public static void SetZoom(Transform character, float zoom)
		{
			if (Mathf.Approximately(zoom, 1f))
			{
				Zooms.Remove(character);
			}
			else
			{
				Zooms[character] = zoom;
			}
		}

		public static float GetZoom(Transform character)
		{
			return Zooms.TryGetValue(character, out float zoom) ? zoom : 1f;
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
		private static void Register()
		{
			UnityAction<Scene, LoadSceneMode> handler = OnSceneLoaded;
			SceneManager.sceneLoaded -= handler;
			SceneManager.sceneLoaded += OnSceneLoaded;
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			for (int i = 0; i < array.Length; i++)
			{
				RectTransform rectTransform = array[i];
				if (!(rectTransform.name == "StandingCG"))
				{
					continue;
				}
				GameObject gameObject = rectTransform.gameObject;
				Scene scene2 = gameObject.scene;
				if (!(scene2 == scene))
				{
					continue;
				}
				if (rectTransform.GetComponent<SpeakerFocus>() == null)
				{
					rectTransform.gameObject.AddComponent<SpeakerFocus>();
				}
			}
		}

		private void OnEnable()
		{
			DialogueManager.SpeakerChanged += OnSpeaker;
		}

		private void OnDisable()
		{
			DialogueManager.SpeakerChanged -= OnSpeaker;
		}

		private void OnSpeaker(string speaker)
		{
			_speaker = speaker;
			if (speaker == null)
			{
				Suspended = false;
				Zooms.Clear();
			}
		}

		private void OnDestroy()
		{
			foreach (Actor actor in _actors.Values)
			{
				actor.stageOffset = Vector2.zero;
				actor.stageScale = 1f;
				Apply(actor, 1f);
			}
		}

		private void LateUpdate()
		{
			float step = (duration > 0f) ? (Time.unscaledDeltaTime / duration) : 1f;
			foreach (Transform child in base.transform)
			{
				Actor actor = GetActor(child);
				if (actor == null)
				{
					continue;
				}
				float target = (useFocus && !Suspended) ? Target(child.name) : 1f;
				GameObject gameObject = child.gameObject;
				bool active = gameObject.activeInHierarchy;
				if (active && actor.wasActive)
				{
					target = Mathf.MoveTowards(actor.focus, target, step);
				}
				actor.focus = target;
				actor.wasActive = active;
				if (ChatStage.Active || ChatStage.Preview)
				{
					if (ChatStage.TryGet(child.name, out ChatStageCast layout))
					{
						actor.stageOffset = layout.offset;
						actor.stageScale = (layout.scale > 0f) ? layout.scale : 1f;
						Apply(actor, actor.focus);
						continue;
					}
				}
				if (!active || ChatStage.Active || ChatStage.Preview)
				{
					actor.stageOffset = Vector2.zero;
					actor.stageScale = 1f;
				}
				Apply(actor, actor.focus);
			}
		}

		private float Target(string cast)
		{
			if (_speaker == null)
			{
				return 1f;
			}
			if (_speaker.Length == 0)
			{
				return 0f;
			}
			if (_nameToCast == null)
			{
				LoadNames();
			}
			if (_nameToCast.TryGetValue(_speaker.Trim(), out string value) && value != null)
			{
				string castName = (value == playerCast) ? playerCast : value;
				if (cast.StartsWith(castName, StringComparison.OrdinalIgnoreCase))
				{
					return 1f;
				}
			}
			return 0f;
		}

		private float PlayerCastFocused(string cast)
		{
			return cast.StartsWith(playerCast, StringComparison.OrdinalIgnoreCase) ? 1f : 0f;
		}

		private string SpeakerCast(string speaker)
		{
			if (_nameToCast == null)
			{
				LoadNames();
			}
			if (speaker == null)
			{
				return null;
			}
			string key = speaker.Trim();
			if (_nameToCast != null && _nameToCast.TryGetValue(key, out string value))
			{
				return value;
			}
			return null;
		}

		private Actor GetActor(Transform child)
		{
			if (_actors.TryGetValue(child, out Actor actor))
			{
				for (int i = 0; i < actor.graphics.Length; i++)
				{
					if (actor.graphics[i] == null)
					{
						Apply(actor, 1f);
						_actors.Remove(child);
						actor = null;
						break;
					}
				}
				if (actor != null)
				{
					return actor;
				}
			}
			RectTransform rect = child as RectTransform;
			if (rect == null)
			{
				return null;
			}
			actor = new Actor
			{
				rect = rect,
				baseScale = rect.localScale,
				basePos = rect.anchoredPosition,
				graphics = child.GetComponentsInChildren<Graphic>(true)
			};
			actor.baseColors = new Color[actor.graphics.Length];
			for (int i = 0; i < actor.graphics.Length; i++)
			{
				actor.baseColors[i] = actor.graphics[i].color;
			}
			Vector3[] corners = new Vector3[4];
			bool hasBounds = false;
			for (int i = 0; i < actor.graphics.Length; i++)
			{
				actor.graphics[i].rectTransform.GetWorldCorners(corners);
				for (int j = 0; j < 4; j++)
				{
					Vector3 local = rect.InverseTransformPoint(corners[j]);
					if (!hasBounds)
					{
						actor.bottomY = local.y;
						actor.topY = local.y;
						hasBounds = true;
					}
					else if (local.y < actor.bottomY)
					{
						actor.bottomY = local.y;
					}
					else if (local.y > actor.topY)
					{
						actor.topY = local.y;
					}
				}
			}
			_actors[child] = actor;
			return actor;
		}

		private void Apply(Actor a, float focus)
		{
			// HYPOTHESIS: the color/scale/position arithmetic below was lost in the
			// Cpp2IL native lift; see the header notes for the recovered skeleton
			// and the evidence for these formulas.
			float brightness = Mathf.Lerp(dimBrightness, 1f, focus);
			for (int i = 0; i < a.graphics.Length; i++)
			{
				if (a.graphics[i] != null)
				{
					Color color = a.baseColors[i];
					a.graphics[i].color = new Color(color.r * brightness, color.g * brightness, color.b * brightness, color.a);
				}
			}
			if (a.rect != null)
			{
				float focusScale = Mathf.Lerp(dimScale, 1f, focus);
				float zoom = Zooms.TryGetValue(a.rect, out float zoomValue) ? zoomValue : 1f;
				a.rect.localScale = a.baseScale * (focusScale * zoom * a.stageScale);
				Nudges.TryGetValue(a.rect, out Vector2 nudge);
				float offsetY = Mathf.Lerp(dimOffsetY, 0f, focus);
				Vector2 position = a.basePos + a.stageOffset + nudge * focus;
				position.y += offsetY;
				a.rect.anchoredPosition = position;
			}
		}

		private void LoadNames()
		{
			_nameToCast = new Dictionary<string, string>();
			TextAsset textAsset = Resources.Load<TextAsset>(NamesFile);
			if (textAsset == null)
			{
				Debug.LogWarning("[SpeakerFocus] Resources/Localization/SpeakerNames.csv not found");
				return;
			}
			string[] lines = textAsset.text.Split('\n', StringSplitOptions.None);
			for (int i = 1; i < lines.Length; i++)
			{
				string[] columns = lines[i].Replace("\r", "").Split(',', StringSplitOptions.None);
				if (columns.Length < 2)
				{
					continue;
				}
				string cast = columns[0].Trim();
				if (cast.Length == 0)
				{
					continue;
				}
				for (int c = 1; c < columns.Length; c++)
				{
					string[] aliases = columns[c].Split('|', StringSplitOptions.None);
					for (int a = 0; a < aliases.Length; a++)
					{
						string alias = aliases[a].Trim();
						if (alias.Length > 0)
						{
							_nameToCast[alias] = cast;
						}
					}
				}
			}
		}
	}
}
