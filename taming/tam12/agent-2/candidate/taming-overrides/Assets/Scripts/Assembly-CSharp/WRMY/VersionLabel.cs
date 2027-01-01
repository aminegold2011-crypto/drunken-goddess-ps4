using System;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

// tam11 override (owner agent-18). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D):
//   Boot (RVA 0x1452d0), OnSceneLoaded (0x145418), AddStartMenu (0x145508),
//   AddDesktop (0x1456b4), Find (0x1457e8), Create (0x145a10), OnEnable (0x145fbc),
//   Refresh (0x145fd0) and .ctor (0x14616c) control flow and literals are recovered
// from IL. Unrecovered struct constants / native reads are marked HYPOTHESIS or
// UNRECOVERED inline below and in taming/tam11/MANIFEST.json.
namespace WRMY
{
	public class VersionLabel : MonoBehaviour
	{
		private Text _text;

		private static readonly Color StartInk;

		private static readonly Color StartShadow;

		private static readonly Color TaskbarInk;

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Boot()
		{
			UnityAction<Scene, LoadSceneMode> handler = OnSceneLoaded;
			SceneManager.sceneLoaded -= handler;
			handler = OnSceneLoaded;
			SceneManager.sceneLoaded += handler;
			Scene active = SceneManager.GetActiveScene();
			if (!active.IsValid() || !active.isLoaded)
			{
				return;
			}
			if (active.name == "StartMenu")
			{
				AddStartMenu(active);
			}
			else if (active.name == "Lobby")
			{
				AddDesktop(active);
			}
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			if (!scene.IsValid() || !scene.isLoaded)
			{
				return;
			}
			if (scene.name == "StartMenu")
			{
				AddStartMenu(scene);
			}
			else if (scene.name == "Lobby")
			{
				AddDesktop(scene);
			}
		}

		private static void AddStartMenu(Scene scene)
		{
			Transform license = Find(scene, "LicenseButton", null);
			if (license == null || license.parent == null)
			{
				Debug.LogWarning("[VersionLabel] StartMenu: LicenseButton not found.");
				return;
			}
			Transform parent = license.parent;
			// HYPOTHESIS: the recovered IL passes an uninitialised local Color to Create
			// and reuses another uninitialised local for the Shadow effectColor (all Color
			// constructions were lost). The three static color fields (StartInk,
			// StartShadow, TaskbarInk) are initialized but never read in the recovered IL,
			// so the start-menu text is mapped to StartInk and its shadow to StartShadow.
			VersionLabel label = Create(parent, 24, StartInk, TextAnchor.LowerRight);
			RectTransform rt = (RectTransform)label.transform;
			// HYPOTHESIS: the shared layout Vector2 local (used for pivot, sizeDelta,
			// anchoredPosition and Shadow.effectDistance) was never initialized in the
			// recovered IL; mapped to Vector2.zero.
			Vector2 layout = Vector2.zero;
			rt.pivot = layout;
			rt.sizeDelta = layout;
			rt.anchoredPosition = layout;
			Shadow shadow = label.gameObject.AddComponent<Shadow>();
			shadow.effectColor = StartShadow;
			shadow.effectDistance = layout;
		}

		private static void AddDesktop(Scene scene)
		{
			Transform desktop = Find(scene, "Desktop", "PC");
			if (desktop == null)
			{
				Debug.LogWarning("[VersionLabel] Lobby: PC/Desktop not found.");
				return;
			}
			// HYPOTHESIS: uninitialised Color local in the recovered IL; mapped to
			// TaskbarInk (the only remaining static Color field, intended for the Lobby
			// taskbar label).
			VersionLabel label = Create(desktop, 30, TaskbarInk, TextAnchor.MiddleCenter);
			RectTransform rt = (RectTransform)label.transform;
			// HYPOTHESIS: uninitialised shared layout Vector2 local in the recovered IL;
			// mapped to Vector2.zero.
			Vector2 layout = Vector2.zero;
			rt.pivot = layout;
			rt.sizeDelta = layout;
			rt.anchoredPosition = layout;
		}

		private static Transform Find(Scene scene, string name, string parentName)
		{
			Transform[] all = Resources.FindObjectsOfTypeAll<Transform>();
			for (int i = 0; i < all.Length; i++)
			{
				Transform t = all[i];
				if (t == null)
				{
					continue;
				}
				GameObject go = t.gameObject;
				Scene objectScene = go.scene;
				// HYPOTHESIS: the lost call @181BBCFA0 after GameObject.get_scene() took
				// the object scene and the requested scene and produced the boolean that
				// continues the loop; it is mapped to the Scene inequality comparison
				// (filters transforms outside the requested scene).
				if (objectScene != scene)
				{
					continue;
				}
				if (t.name != name)
				{
					continue;
				}
				if (parentName != null)
				{
					Transform parent = t.parent;
					if (parent == null || parent.name != parentName)
					{
						continue;
					}
				}
				return t;
			}
			return null;
		}

		private static VersionLabel Create(Transform parent, int fontSize, Color color, TextAnchor alignment)
		{
			// The recovered IL branches to an NRE artifact when parent is null; a clean
			// null return is used instead.
			if (parent == null)
			{
				return null;
			}
			Transform existing = parent.Find("VersionLabel");
			if (existing != null)
			{
				UnityEngine.Object.Destroy(existing.gameObject);
			}
			GameObject go = new GameObject("VersionLabel", typeof(RectTransform), typeof(Text));
			RectTransform rt = (RectTransform)go.transform;
			rt.SetParent(parent, false);
			// HYPOTHESIS: single uninitialised Vector2 local passed to both anchorMax and
			// anchorMin (IL_0343-IL_036f); mapped to Vector2.zero.
			Vector2 anchor = Vector2.zero;
			rt.anchorMax = anchor;
			rt.anchorMin = anchor;
			Text txt = go.GetComponent<Text>();
			txt.fontSize = fontSize;
			// UNRECOVERED: native load "Unmanaged memory load: [... (Il2CppClass<Text>)+2A8]"
			// between set_fontSize and set_color has no recovered consumer; omitted.
			txt.color = color;
			txt.alignment = alignment;
			txt.horizontalOverflow = HorizontalWrapMode.Overflow;
			txt.verticalOverflow = VerticalWrapMode.Overflow;
			// UNRECOVERED: native load "Unmanaged memory load: [... (Il2CppClass<Text>)+2D0]"
			// between set_verticalOverflow and set_raycastTarget has no recovered
			// consumer; omitted.
			txt.raycastTarget = false;
			VersionLabel label = go.AddComponent<VersionLabel>();
			label._text = txt;
			label.Refresh();
			return label;
		}

		private void OnEnable()
		{
			Refresh();
		}

		private void Refresh()
		{
			if (_text == null)
			{
				return;
			}
			Font font = null;
			if (DataManager.instance != null)
			{
				font = DataManager.instance.GetCurrentFont();
			}
			if (font == null)
			{
				font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			_text.font = font;
			// UNRECOVERED: native load @1829A6D04 between set_font and the version
			// concatenation; the recovered IL folds it into an unconditional branch whose
			// two paths converge immediately with no observable effect; omitted.
			string version = Application.version;
			// IL-literal: the recovered IL loads the string literal "Demo" as the
			// argument of String.IsNullOrEmpty, which is statically false, so " Demo" is
			// always appended. This may originally have been a demo-build flag (DataManager
			// has a static DemoBuild field, but no such load exists in the IL); the literal
			// behavior is kept.
			string suffix = "";
			if (!string.IsNullOrEmpty("Demo"))
			{
				suffix = " Demo";
			}
			_text.text = "ver " + version + suffix;
		}

		static VersionLabel()
		{
			// UNRECOVERED HYPOTHESIS: .cctor (RVA 0x146180) contains three lost Color
			// initializers ("Unmanaged memory load: [181F44C90]" for StartInk,
			// "[181F45310]" for StartShadow, and an uninitialised local for TaskbarInk).
			// No native GameAssembly.dll or captured frame is available to recover the
			// actual values. The colors below are the tam11 helper agent-36 hypotheses
			// (dark-brown start-menu ink, translucent black shadow, light cream lobby
			// taskbar ink); they are NOT verified against the original runtime.
			StartInk = new Color(0.3059f, 0.1647f, 0.0667f, 1f);
			StartShadow = new Color(0f, 0f, 0f, 0.5f);
			TaskbarInk = new Color(1f, 0.9333f, 0.8824f, 1f);
		}
	}
}
