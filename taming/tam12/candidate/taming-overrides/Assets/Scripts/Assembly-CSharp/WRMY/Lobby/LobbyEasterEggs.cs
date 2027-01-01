using System;
using System.Collections;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	/// <summary>
	/// Lobby clickable easter eggs: the lamp flicker and the flower pot.
	/// Reconstructed from the recovered managed-assembly IL
	/// (tam11 evidence, RVAs 0x15b664..0x15d6d0):
	///   Attach 0x15b7a0, SetLampLit 0x15b870, Init 0x15b9b0, SetUpPot 0x15bcfc,
	///   ShowPot 0x15bfb4, Update 0x15c1cc, OnLampClick 0x15c2b8, Flicker 0x15c4f0,
	///   LampScold 0x15c540, Today 0x15c8bc, OnPotClick 0x15c954, Wobble 0x15cac8,
	///   Break 0x15cb98, PlaySound 0x15cbe8, Say 0x15cd3c, Blocked 0x15cdb4,
	///   NewRect 0x15cf50, CreateOutline 0x15d218, CreateHit 0x15d360, .cctor 0x15d580.
	///
	/// Recovered exactly:
	///   - FlickerSteps = { 0.07f, 0.06f, 0.12f, 0.05f, 0.22f, 0.08f, 0.06f }, s_lampScoldedDate = -1.
	///   - PotBase = new Vector2(1196f, 1450f) (cctor immediates 0x44958000 / 0x44b54000),
	///     LayerWidth = 3840f, LayerHeight = 2160f, WobbleAngle 6f, WobbleTime 0.6f, WobbleCycles 2.5f.
	///   - All dialogue keys, audio/sprite field binding, iterator yields and state order.
	///
	/// UNRECOVERED (documented in reports/taming/tam11.md):
	///   - LampBox / PotBox / SparkleBox: cctor loaded them from native static data
	///     ([181F45560], [181F45590], [181F45490]); the original GameAssembly.dll is not
	///     available, so only their existence is recovered. Sizes/offsets below are
	///     reconstruction estimates.
	///   - ToLocal body is truncated in the recovered assembly (only "ldloc 0; ret").
	///     Reconstructed as pixel -> centered layer coordinates using LayerWidth/LayerHeight.
	///   - Sparkle Update pulse values and the lost CreateOutline sprite paths.
	///   - SetUpPot loc-15 Vector2 substitutions (pot/sparkle rect anchoredPosition and
	///     sizeDelta; see HYPOTHESIS comment in SetUpPot).
	/// </summary>
	public class LobbyEasterEggs : MonoBehaviour
	{
		private enum PotLook
		{
			Normal = 0,
			Broken = 1,
			Gone = 2
		}

		private const float LayerWidth = 3840f;

		private const float LayerHeight = 2160f;

		// Recovered PotBase from .cctor: (1196f, 1450f) in 3840x2160 layer pixels.
		private static readonly Vector2 PotBase = new Vector2(1196f, 1450f);

		// UNRECOVERED native static-data rects (see class summary). Reconstruction estimates.
		private static readonly Rect LampBox = new Rect(0f, 0f, 180f, 200f);

		private static readonly Rect PotBox = new Rect(PotBase.x - 150f, PotBase.y - 180f, 300f, 360f);

		private static readonly Rect SparkleBox = new Rect(PotBase.x - 100f, PotBase.y - 100f, 200f, 200f);

		private const int BreakOnClick = 3;

		private const float WobbleAngle = 6f;

		private const float WobbleTime = 0.6f;

		private const float WobbleCycles = 2.5f;

		private const string PotBrokenDialogue = "Lobby/pot_broken";

		private const string LeaveItDialogue = "Lobby/pot_leave_it";

		private static readonly float[] FlickerSteps = new float[7] { 0.07f, 0.06f, 0.12f, 0.05f, 0.22f, 0.08f, 0.06f };

		private const int LampScoldOnClick = 3;

		private const float LampComboGap = 3f;

		private const string LampArinDialogue = "Lobby/lamp_arin";

		private const string LampDanaDialogue = "Lobby/lamp_dana";

		private const string LampSelfDialogue = "Lobby/lamp_self";

		private const string LampStopDialogue = "Lobby/lamp_stop";

		private int _lampCombo;

		private float _lampLastClick = -100f;

		private static int s_lampScoldedDate = -1;

		[Tooltip("Played when the flower pot breaks")]
		[SerializeField]
		private AudioClip potBreakSound;

		[Tooltip("Played when the flower pot wobbles (not when it breaks)")]
		[SerializeField]
		private AudioClip potShakeSound;

		[Tooltip("Played when the lamp flickers")]
		[SerializeField]
		private AudioClip lampFlickerSound;

		[Tooltip("Played when Dana starts cleaning up the broken pot (her talk closes, the screen goes dark)")]
		[SerializeField]
		private AudioClip broomSweepSound;

		[Tooltip("Lobby background without the tree (shown while the broken pot is cleaned away)")]
		[SerializeField]
		private Sprite lobbyBackgroundNoTree;

		private GameObject _lampOn;

		private GameObject _danaSD;

		private Image _background;

		private Sprite _backgroundNormal;

		private RectTransform _potPivot;

		private RectTransform _potHit;

		private GameObject _potNormal;

		private GameObject _potBroken;

		private Image _sparkle;

		private int _potClicks;

		private bool _lampBusy;

		private bool _potBusy;

		private Coroutine _wobble;

		private static PlayerData Player
		{
			get
			{
				if (DataManager.instance != null)
				{
					return DataManager.instance.nowPlayer;
				}
				return null;
			}
		}

		private static bool BusinessHours
		{
			get
			{
				PlayerData player = Player;
				if (player == null)
				{
					return true;
				}
				return player._shopState != 2;
			}
		}

		private static bool ArinInLobby
		{
			get
			{
				// Recovered IL: ArinLobbyFlow.Instance != null && <GameObject field> != null
				// && <GameObject field>.activeInHierarchy. The field was an unmanaged load
				// (+0x48); lobbySD is the Arin SD sitting in the lobby (ArinLobbyFlow.cs).
				ArinLobbyFlow flow = ArinLobbyFlow.Instance;
				if (flow != null && flow.lobbySD != null)
				{
					return flow.lobbySD.activeInHierarchy;
				}
				return false;
			}
		}

		private bool DanaHere
		{
			get
			{
				if (_danaSD == null)
				{
					return false;
				}
				return _danaSD.activeInHierarchy;
			}
		}

		public static void Attach(GameObject host, GameObject lampOn, GameObject danaSD)
		{
			if (host == null || lampOn == null)
			{
				return;
			}
			LobbyEasterEggs component = host.GetComponent<LobbyEasterEggs>();
			if (component == null)
			{
				component = host.AddComponent<LobbyEasterEggs>();
			}
			component.Init(lampOn, danaSD);
		}

		public static void SetLampLit(GameObject lampOn, bool lit)
		{
			if (lampOn == null)
			{
				return;
			}
			lampOn.SetActive(lit);
			Transform parent = lampOn.transform.parent;
			if (parent != null)
			{
				Transform off = parent.Find("Lamp_Off");
				if (off != null)
				{
					off.gameObject.SetActive(!lit);
				}
			}
		}

		private void Init(GameObject lampOn, GameObject danaSD)
		{
			_lampOn = lampOn;
			_danaSD = danaSD;
			Transform lampRoot = lampOn.transform.parent;
			if (lampRoot != null && lampRoot.Find("LampHit") == null)
			{
				Vector2 parentPos = ToLocal(new Vector2(LampBox.center.x, LampBox.center.y));
				// UNRECOVERED sprite path: the IL string operand for Resources.Load was
				// lost; "LobbyProps/lamp_outline" is a reconstruction estimate only.
				GameObject outline = CreateOutline("LampOutline", lampRoot, LampBox, parentPos, "LobbyProps/lamp_outline");
				CreateHit("LampHit", lampRoot, LampBox, parentPos, OnLampClick, outline);
			}
			Transform lobbyRoot = ((lampRoot != null) ? lampRoot.parent : null);
			Transform bg = ((lobbyRoot != null) ? lobbyRoot.Find("BG_Lobby") : null);
			if (bg != null && _background == null)
			{
				_background = bg.GetComponent<Image>();
				if (_background != null)
				{
					_backgroundNormal = _background.sprite;
				}
			}
			Transform pot = ((lobbyRoot != null) ? lobbyRoot.Find("FlowerPot") : null);
			if (pot != null && _potPivot == null)
			{
				SetUpPot(pot);
			}
		}

		private void SetUpPot(Transform pot)
		{
			Transform normal = pot.Find("FlowerPot_Normal");
			Transform broken = pot.Find("FlowerPot_Broken");
			if (normal == null || broken == null)
			{
				return;
			}
			_potNormal = normal.gameObject;
			_potBroken = broken.gameObject;
			_potPivot = NewRect("PotPivot", pot);
			Vector2 potPos = ToLocal(PotBase);
			// HYPOTHESIS (tam11 IL audit): SetUpPot IL (RVA 0x15bcfc, 681 B) loads one
			// uninitialised Vector2 local (loc 15) for _potPivot.anchoredPosition/
			// sizeDelta and reuses that same lost local for the sparkle rect below,
			// while ToLocal itself is a 5-byte stub. potPos / Vector2.zero / SparkleBox
			// sizes are reconstruction estimates, not recovered values.
			_potPivot.anchoredPosition = potPos;
			_potPivot.sizeDelta = Vector2.zero;
			normal.SetParent(_potPivot, true);
			broken.SetParent(_potPivot, true);
			// Recovered IL (RVA 0x15bcfc, code size 681) contains NO CreateOutline
			// call in SetUpPot and no "PotOutline" string (assembly #US strings:
			// only "LampOutline" and "LobbyProps/pot_sparkle"). Local 19 (outline)
			// is uninitialized at the CreateHit call (IL_012e; ldstr "PotHit" at
			// IL_0113), so
			// pass null instead of an invented outline object / nonexistent
			// Resources path. Exported Resources/lobbyprops holds lamp_ptover.png
			// and pot_ptover.png (both unreferenced by any recovered string) -
			// candidate only, not proof.
			_potHit = CreateHit("PotHit", _potPivot, PotBox, potPos, OnPotClick, null);
			RectTransform sparkleRt = NewRect("PotSparkle", _potPivot);
			sparkleRt.anchoredPosition = Vector2.zero;
			sparkleRt.sizeDelta = new Vector2(SparkleBox.width, SparkleBox.height);
			_sparkle = sparkleRt.gameObject.AddComponent<Image>();
			_sparkle.sprite = Resources.Load<Sprite>("LobbyProps/pot_sparkle");
			_sparkle.raycastTarget = false;
			sparkleRt.gameObject.SetActive(false);
			bool brokenToday = false;
			PlayerData player = Player;
			if (player != null)
			{
				brokenToday = player.lobbyPotBrokenDay - player.daysSinceArinArrived == 0;
			}
			ShowPot((PotLook)(brokenToday ? 2 : 0));
		}

		private void ShowPot(PotLook look)
		{
			_potNormal.SetActive(look == PotLook.Normal);
			_potBroken.SetActive(look == PotLook.Broken);
			if (_sparkle != null)
			{
				bool showSparkle = look == PotLook.Broken && _sparkle.sprite != null;
				_sparkle.gameObject.SetActive(showSparkle);
			}
			if (_potHit != null)
			{
				_potHit.gameObject.SetActive(look == PotLook.Normal);
			}
			if (_background != null && lobbyBackgroundNoTree != null)
			{
				_background.sprite = ((look == PotLook.Gone) ? lobbyBackgroundNoTree : _backgroundNormal);
			}
		}

		private void Update()
		{
			if (_sparkle != null && _sparkle.gameObject.activeInHierarchy)
			{
				// Recovered: time base is Time.unscaledTime * 6f and both localScale and
				// color are written. The Mathf call (@1803B1560) and its output values were
				// lost by Cpp2IL; pulse below is a reconstruction using the recovered rate.
				float wave = Mathf.Sin(Time.unscaledTime * 6f);
				float scale = 1f + wave * 0.08f;
				_sparkle.rectTransform.localScale = new Vector3(scale, scale, 1f);
				Color color = _sparkle.color;
				color.a = 0.65f + wave * 0.35f;
				_sparkle.color = color;
			}
		}

		private void OnLampClick()
		{
			if (_lampBusy || Blocked())
			{
				return;
			}
			int today = Today();
			if (s_lampScoldedDate == today)
			{
				Say(LampStopDialogue);
				return;
			}
			bool scold = false;
			PlayerData player = Player;
			if (!(player != null && player._shopState == 2))
			{
				if (Time.unscaledTime - _lampLastClick > LampComboGap)
				{
					_lampCombo = 0;
				}
				int combo = _lampCombo + 1;
				_lampLastClick = Time.unscaledTime;
				_lampCombo = combo;
				scold = combo >= LampScoldOnClick;
			}
			StartCoroutine(Flicker(scold));
		}

		private IEnumerator Flicker(bool scold)
		{
			_lampBusy = true;
			PlaySound(lampFlickerSound);
			bool lit = true;
			for (int i = 0; i < FlickerSteps.Length; i++)
			{
				lit = !lit;
				SetLampLit(_lampOn, lit);
				yield return new WaitForSeconds(FlickerSteps[i]);
			}
			SetLampLit(_lampOn, true);
			_lampBusy = false;
			if (scold)
			{
				LampScold();
			}
		}

		private void LampScold()
		{
			_lampCombo = 0;
			int today = 0;
			PlayerData player = Player;
			if (player != null)
			{
				today = player.currentYear * 100 + player.currentMonth;
				today = today * 100 + player.currentDay;
			}
			s_lampScoldedDate = today;
			DialogueTrigger trigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
			if (trigger != null)
			{
				if (ArinInLobby)
				{
					trigger.Arin_LobbyTalk(LampArinDialogue);
					return;
				}
				if (DanaHere)
				{
					trigger.Dana_LobbyTalk(LampDanaDialogue);
					return;
				}
			}
			Say(LampSelfDialogue);
		}

		private static int Today()
		{
			PlayerData player = Player;
			if (player == null)
			{
				return 0;
			}
			return player.currentYear * 10000 + player.currentMonth * 100 + player.currentDay;
		}

		private void OnPotClick()
		{
			if (_potBusy || Blocked())
			{
				return;
			}
			_potClicks++;
			if (_potClicks >= BreakOnClick)
			{
				PlayerData player = Player;
				if (player != null && !player.lobbyPotBrokenOnce && DanaHere)
				{
					Wobble();
					_potBusy = true;
					StartCoroutine(Break(player));
				}
				else
				{
					Say(LeaveItDialogue);
				}
			}
			else
			{
				Wobble();
			}
		}

		private void Wobble()
		{
			if (_wobble != null)
			{
				StopCoroutine(_wobble);
			}
			_wobble = StartCoroutine(WobbleRoutine());
		}

		private IEnumerator WobbleRoutine()
		{
			float t = 0f;
			while (t < WobbleTime)
			{
				float angle = Mathf.Sin(t / WobbleTime * WobbleCycles * 2f * Mathf.PI) * WobbleAngle;
				if (_potPivot != null)
				{
					_potPivot.localRotation = Quaternion.Euler(0f, 0f, angle);
				}
				yield return null;
				t += Time.deltaTime;
			}
			if (_potPivot != null)
			{
				_potPivot.localRotation = Quaternion.identity;
			}
			_wobble = null;
		}

		private IEnumerator Break(PlayerData p)
		{
			yield return new WaitForSeconds(0.3f);
			if (_wobble != null)
			{
				StopCoroutine(_wobble);
			}
			if (_potPivot != null)
			{
				_potPivot.localRotation = Quaternion.identity;
			}
			ShowPot(PotLook.Broken);
			PlaySound(potBreakSound);
			if (p != null)
			{
				p.lobbyPotBrokenOnce = true;
				p.lobbyPotBrokenDay = p.daysSinceArinArrived;
			}
			yield return new WaitForSeconds(0.7f);
			Action onEnd = () =>
			{
				PlaySound(broomSweepSound);
				Action onBlack = () =>
				{
					ShowPot(PotLook.Gone);
					_potBusy = false;
					DataManager.instance.AutoSave();
				};
				if (FadeInOut.Instance != null)
				{
					FadeInOut.Instance.FadeThrough(onBlack);
				}
				else
				{
					onBlack();
				}
			};
			DialogueTrigger trigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
			if (trigger != null)
			{
				trigger.Dana_PotBroken(onEnd);
			}
			else
			{
				onEnd();
			}
		}

		private void PlaySound(AudioClip clip)
		{
			if (clip == null)
			{
				return;
			}
			DialogueTrigger trigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
			AudioSource source = ((trigger != null) ? trigger.StageSESource : null);
			if (source == null)
			{
				source = GetComponent<AudioSource>();
				if (source == null)
				{
					source = gameObject.AddComponent<AudioSource>();
					source.playOnAwake = false;
				}
			}
			source.PlayOneShot(clip);
		}

		private static void Say(string dialogue)
		{
			DialogueManager manager = UnityEngine.Object.FindAnyObjectByType<DialogueManager>();
			if (manager != null)
			{
				manager.OnDialogueLineStart = null;
				manager.OnDialogueEnd = null;
				manager.ShowDialogue(dialogue);
			}
		}

		private static bool Blocked()
		{
			DialogueManager manager = UnityEngine.Object.FindAnyObjectByType<DialogueManager>();
			if (manager != null && manager.isDialogue)
			{
				return true;
			}
			FadeInOut fade = FadeInOut.Instance;
			if (fade == null)
			{
				return false;
			}
			return fade.BlackAlpha > 0.01f;
		}

		private static Vector2 ToLocal(Vector2 pixel)
		{
			// Recovered IL body is truncated (RVA 0x15cf3c, 5 bytes: return default).
			// Reconstruction: convert 3840x2160 layer pixel coordinates to local
			// coordinates centered on the layer origin (anchors/pivot 0.5,0.5).
			return new Vector2(pixel.x - LayerWidth * 0.5f, pixel.y - LayerHeight * 0.5f);
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			GameObject go = new GameObject(name, typeof(RectTransform));
			Transform t = go.transform;
			Transform rt = t;
			RectTransform rectTransform = rt as RectTransform;
			if (rectTransform == null)
			{
				return null;
			}
			rectTransform.SetParent(parent, false);
			Vector2 anchor = new Vector2(0.5f, 0.5f);
			rectTransform.pivot = anchor;
			rectTransform.anchorMax = anchor;
			rectTransform.anchorMin = anchor;
			return rectTransform;
		}

		private static GameObject CreateOutline(string name, Transform parent, Rect box, Vector2 parentPos, string sprite)
		{
			RectTransform rt = NewRect(name, parent);
			if (rt == null)
			{
				return null;
			}
			Vector2 center = new Vector2(box.center.x, box.center.y);
			rt.anchoredPosition = ToLocal(center) - parentPos;
			rt.sizeDelta = new Vector2(box.width, box.height);
			GameObject go = rt.gameObject;
			Image image = go.AddComponent<Image>();
			image.sprite = Resources.Load<Sprite>(sprite);
			image.raycastTarget = false;
			go.SetActive(false);
			return go;
		}

		private static RectTransform CreateHit(string name, Transform parent, Rect box, Vector2 parentPos, UnityAction onClick, GameObject outline)
		{
			RectTransform rt = NewRect(name, parent);
			if (rt == null)
			{
				return null;
			}
			Vector2 center = new Vector2(box.center.x, box.center.y);
			rt.anchoredPosition = ToLocal(center) - parentPos;
			rt.sizeDelta = new Vector2(box.width, box.height);
			GameObject go = rt.gameObject;
			Image image = go.AddComponent<Image>();
			// Recovered IL loads an uninitialized Color local here (lost constant);
			// transparent color keeps the hit area invisible while still raycastable.
			image.color = new Color(0f, 0f, 0f, 0f);
			Button button = go.AddComponent<Button>();
			button.transition = Selectable.Transition.None;
			button.onClick.AddListener(onClick);
			if (outline != null)
			{
				PropHover hover = go.AddComponent<PropHover>();
				hover.outline = outline;
			}
			return rt;
		}
	}
}
