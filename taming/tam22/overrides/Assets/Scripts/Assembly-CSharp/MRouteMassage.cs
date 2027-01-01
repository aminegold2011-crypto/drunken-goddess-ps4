using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

// Reconstructed from the recovered Assembly-CSharp.dll
// (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted IL plus ILSpy 11.3.0.10298 decompilation):
//   get_Instance 0x667e8, set_Instance 0x66800, get_IsOn 0x6681c,
//   get_State 0x668a0, Awake 0x668f0, OnDestroy 0x66908, ResolveOn 0x6695c,
//   Start 0x66b44, PlaySequence 0x66bb0 (+ <PlaySequence>d__47.MoveNext 0x1c6900,
//   DisplayClass47_1.PlaySequence lambda 0x1c683c, bool lambda 0x1c68c8),
//   ActionZones 0x66c14, ApplyAction 0x6712c, AddMGauge 0x6776c
//   (+ AddMGauge level-up lambda 0x67b68), RebelRoutine 0x67960
//   (+ <RebelRoutine>d__51.MoveNext 0x1c71f4), .ctor 0x679b0.
//
// HYPOTHESIS notes (Cpp2IL lost operands/initializers at these sites; restored
// from surviving constants, serialized field names/tooltips and sibling
// SRouteMassage / MTimingBar / MassageGaugeUI code):
//   - .ctor serialized defaults. Every scalar survives as an r4/r4-store and is
//     restored verbatim. Vector2 fields lost their second component (the lift
//     keeps only the first 4-byte immediate); the component bit patterns
//     survive as paired immediates:
//       barSize = (720f, 48f)            [0x44340000, 0x42400000]
//       barOffset = Vector2.zero         [zeroVector static load survived]
//       limitZoneWidth = (0.3f, 0.08f)   [0x3E99999A, 0x3DA3D70A]
//       mZoneWidth = (0.08f, 0.3f)       [0x3DA3D70A, 0x3E99999A]
//       properWidth = (0.15f, 0.4f)      [0x3E19999A, 0x3ECCCCCD]
//       harshShare = (0.3f, 0.7f)        [0x3E99999A, 0x3F333333]
//     The pairing order matches each field's tooltip: limit zone narrows from
//     level 1 to level 10 (0.3 -> 0.08), M zone widens from arousal 0 to 100
//     (0.08 -> 0.3), "just right" widens from arousal 0 to 100 (0.15 -> 0.4),
//     harsh share grows from M 0 to M 100 (0.3 -> 0.7).
//   - .ctor Color defaults. Each of the six Color fields receives a Color local
//     whose initializer was dropped, leaving only a packed 4-byte RGBA constant
//     (zero-extended to i64) in declaration order. Restored as Color32 literals
//     (memory layout R,G,B,A bytes little-endian), which decode to a coherent
//     palette and are assigned in field declaration order:
//       barColor      = Color32(30, 26, 23, 230)   [3860273694 = 0xE6171A1E]
//       limitZoneColor= Color32(55, 112, 208, 255) [4291850295 = 0xFFD07037]
//       mZoneColor    = Color32(232, 80, 106, 255) [4285157608 = 0xFF6A50E8]
//       weakColor     = Color32(138, 138, 138, 255)[4287269514 = 0xFF8A8A8A]
//       properColor   = Color32(92, 194, 122, 255) [4286235228 = 0xFF7AC25C]
//       harshColor    = Color32(229, 86, 99, 255)  [4284700389 = 0xFF6356E5]
//     The last three (grey / green / red) make the weak / proper / harsh roles
//     unambiguous; the first three follow the same declaration-order sequence.
//   - Float interpolation expressions were lifted as `(0 - field) * t + field`
//     with one Vector2 component dropped. Restored as the standard
//     Mathf.Lerp(field.x, field.y, t) in ActionZones (limitZoneWidth at level
//     t=(level-1)/9, mZoneWidth at arousal/100) and RebelRoutine (properWidth
//     at arousal/100, harshShare at player.m/100). HYPOTHESIS, high confidence.
//   - MTimingBar.Run takes four parameters; the fourth argument is an
//     uninitialized float local in both PlaySequence and RebelRoutine. The
//     serialized field needleSpeedVariance (0.25f, tooltip "Each pass the needle
//     speed changes randomly by up to this ratio") is stored in .ctor and never
//     loaded anywhere else in the lifted IL; MTimingBar.Run's own default for
//     speedVariance is 0.25f. Restored as passing needleSpeedVariance in both
//     calls. HYPOTHESIS, high confidence.
//   - PlaySequence's ActionZones call, MTimingBar.Create(barSize, barOffset,
//     barColor) (two uninitialized Vector2 locals plus a Color local loaded from
//     barColor) and the loop's `bar != null` guard are restored from the
//     serialized fields / lifted condition shape.
//   - DisplayClass47_1.<PlaySequence>b__0(int _, float duration): the
//     onActionStarted delegate load survives but the indirect call itself was
//     dropped. The captured `index` field (set to the loop index, otherwise
//     unread anywhere in the class) and sibling SRouteMassage's PlayAction
//     callback (which null-checks onStarted before invoking) restore it as
//     `onActionStarted?.Invoke(index, duration)`, followed by the surviving
//     `if (info != null) ApplyAction(info, hit, duration)`. HYPOTHESIS, high
//     confidence.
//   - ApplyAction: the limit update result is computed and clamped to 0..100
//     into a dangling local, but the store to State.limit was dropped; the log
//     immediately re-reads State.limit, so the store is restored as
//     `State.limit = Mathf.Clamp(State.limit + delta, 0f, 100f)` before the log.
//     The boxed log arguments (info.level, delta) were dropped; restored from
//     the format string and surviving box sites. HYPOTHESIS, high confidence.
//   - AddMGauge: the AnimateLevelGauge call's duration argument and the
//     constructed Action local were dropped (uninitialized locals at the call);
//     restored as the surviving method's `duration` parameter and the
//     `() => { if (uiManager != null) uiManager.UpdateSM(); }` lambda emitted at
//     0x67b68. HYPOTHESIS, high confidence.
//   - ResolveOn: lifted NullReferenceException/IndexOutOfRange branches and
//     dead `new NullReferenceException()` returns are Cpp2IL null-check
//     artifacts and are removed. The surviving logic reads: if isOn has no
//     value, use MassageModeUI.Instance.CurrentMode == Mode.MRoute when the UI
//     exists, else DataManager.instance.nowPlayer.smChoice == 2 when available,
//     else false; then return isOn.Value.
//   - PlaySequence and RebelRoutine are reproduced as ordinary C# iterators and
//     Action closures, so the compiler emits its own state-machine/display
//     types instead of preserving the lifted nested compiler types
//     (DisplayClass47_0/1, <PlaySequence>d__47, <RebelRoutine>d__51). No other
//     file references those compiler-generated nested types. The
//     PlayActionSequence call keeps the default allowFastForward=false (the
//     lifted fourth argument is an uninitialized bool local).
public class MRouteMassage : MonoBehaviour
{
    [Header("Bar")]
    [SerializeField]
    private Vector2 barSize = new Vector2(720f, 48f);

    [Tooltip("Bar position from the screen center")]
    [SerializeField]
    private Vector2 barOffset = Vector2.zero;

    [Tooltip("Needle speed in bar widths per second")]
    [SerializeField]
    private float needleSpeed = 1.1f;

    [Tooltip("Each pass the needle speed changes randomly by up to this ratio (0.25 = +-25%)")]
    [Range(0f, 0.8f)]
    [SerializeField]
    private float needleSpeedVariance = 0.25f;

    [SerializeField]
    private Color barColor = new Color32(30, 26, 23, 230);

    [SerializeField]
    private Color limitZoneColor = new Color32(55, 112, 208, 255);

    [SerializeField]
    private Color mZoneColor = new Color32(232, 80, 106, 255);

    [Header("Zone Sizes (0~1 of the bar)")]
    [Tooltip("Limit zone width at action level 1 / level 10")]
    [SerializeField]
    private Vector2 limitZoneWidth = new Vector2(0.3f, 0.08f);

    [Tooltip("M zone width at arousal 0 / arousal 100")]
    [SerializeField]
    private Vector2 mZoneWidth = new Vector2(0.08f, 0.3f);

    [Header("Limit")]
    [Tooltip("Actions up to this level don't raise the limit")]
    [SerializeField]
    private int limitFreeLevel = 2;

    [Tooltip("Limit gained per level above the free level")]
    [SerializeField]
    private float limitPerLevel = 4f;

    [Tooltip("Limit lowered when a non-raising action hits the limit zone")]
    [SerializeField]
    private float limitZoneRelief = 8f;

    [Tooltip("Limit gain multiplier when a raising action hits the limit zone")]
    [Range(0f, 1f)]
    [SerializeField]
    private float limitZoneMultiplier = 0.25f;

    [Header("M Gauge")]
    [Tooltip("M gauge gained per action level on an M zone hit")]
    [SerializeField]
    private float mGaugePerLevel = 2f;

    [Tooltip("M value (%) gained each time the M gauge fills up")]
    [SerializeField]
    private float mPerFullGauge = 1f;

    [Header("Suppress (limit 100)")]
    [SerializeField]
    private float suppressNeedleSpeed = 1.4f;

    [Tooltip("'Just right' width at arousal 0 / arousal 100")]
    [SerializeField]
    private Vector2 properWidth = new Vector2(0.15f, 0.4f);

    [Tooltip("Share of the rest that is 'too harsh' at M 0 / M 100 (the remaining share is 'not scary')")]
    [SerializeField]
    private Vector2 harshShare = new Vector2(0.3f, 0.7f);

    [SerializeField]
    private float successLimitDrop = 60f;

    [SerializeField]
    private float successMGauge = 30f;

    [SerializeField]
    private float failLimitDrop = 25f;

    [SerializeField]
    private float failMGauge = -15f;

    [Tooltip("Seconds the limit gauge takes to drop after the suppress bar")]
    [SerializeField]
    private float limitDropSeconds = 1.5f;

    [SerializeField]
    private Color weakColor = new Color32(138, 138, 138, 255);

    [SerializeField]
    private Color properColor = new Color32(92, 194, 122, 255);

    [SerializeField]
    private Color harshColor = new Color32(229, 86, 99, 255);

    private const int LimitZone = 0;

    private const int MZone = 1;

    private const int Weak = 0;

    private const int Proper = 1;

    private const int Harsh = 2;

    private bool? isOn;

    private MTimingBar bar;

    private BodyPoseController body;

    private UIManager uiManager;

    public static MRouteMassage Instance { get; private set; }

    public static bool IsOn
    {
        get
        {
            return Instance != null && Instance.ResolveOn();
        }
    }

    private MassageState State
    {
        get
        {
            return MassageStateManager.Instance.State;
        }
    }

    private void Awake()
    {
        Instance = this;
    }

    private void OnDestroy()
    {
        if (Instance == this)
        {
            Instance = null;
        }
    }

    private bool ResolveOn()
    {
        if (!isOn.HasValue)
        {
            if (MassageModeUI.Instance != null)
            {
                isOn = MassageModeUI.Instance.CurrentMode == MassageModeUI.Mode.MRoute;
            }
            else if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
            {
                isOn = DataManager.instance.nowPlayer.smChoice == 2;
            }
            else
            {
                isOn = false;
            }
        }
        return isOn.Value;
    }

    private void Start()
    {
        if (ResolveOn())
        {
            body = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
            uiManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
        }
    }

    public IEnumerator PlaySequence(List<string> keys, Action<int, float> onActionStarted)
    {
        if (bar == null)
        {
            bar = MTimingBar.Create(barSize, barOffset, barColor);
        }
        for (int i = 0; i < keys.Count; i++)
        {
            if (State.IsSessionOver)
            {
                yield break;
            }
            int index = i;
            string key = keys[i];
            MassageActionInfo info = MassageActionTable.Find(body.CurrentPosePath, key);
            int hit = -1;
            if (info != null && bar != null)
            {
                yield return bar.Run(ActionZones(info.level), needleSpeed, null, needleSpeedVariance);
                hit = bar.Result;
            }
            bool done = false;
            List<string> actionKeys = new List<string> { key };
            Action<int, float> onStarted = (int actionIndex, float duration) =>
            {
                onActionStarted?.Invoke(index, duration);
                if (info != null)
                {
                    ApplyAction(info, hit, duration);
                }
            };
            Action onFinished = () =>
            {
                done = true;
            };
            body.PlayActionSequence(actionKeys, onStarted, onFinished);
            while (!done)
            {
                yield return null;
            }
            if (hit == 1 && info != null)
            {
                AddMGauge(info.level * mGaugePerLevel, 0.8f);
            }
            if (State.limit >= 100f && !State.IsSessionOver)
            {
                yield return RebelRoutine(info != null ? info.part : null);
                if (State.IsRageOver)
                {
                    yield break;
                }
            }
        }
    }

    private List<MTimingBar.Zone> ActionZones(int level)
    {
        float levelT = Mathf.Clamp01((level - 1) / 9f);
        float limitWidth = Mathf.Lerp(limitZoneWidth.x, limitZoneWidth.y, levelT);
        float arousalT = Mathf.Clamp01(State.arousal / 100f);
        float mWidth = Mathf.Lerp(mZoneWidth.x, mZoneWidth.y, arousalT);
        float limitStart = UnityEngine.Random.Range(0.05f, 0.45f - limitWidth);
        float mStart = UnityEngine.Random.Range(0.55f, 0.95f - mWidth);
        return new List<MTimingBar.Zone>
        {
            new MTimingBar.Zone
            {
                start = limitStart,
                end = limitStart + limitWidth,
                color = limitZoneColor,
                labelKey = "mr_zone_limit"
            },
            new MTimingBar.Zone
            {
                start = mStart,
                end = mStart + mWidth,
                color = mZoneColor,
                labelKey = "mr_zone_m"
            }
        };
    }

    private void ApplyAction(MassageActionInfo info, int hit, float duration)
    {
        float delta = Mathf.Max(info.level - limitFreeLevel, 0) * limitPerLevel;
        if (hit == LimitZone)
        {
            if (delta > 0f)
            {
                delta *= limitZoneMultiplier;
            }
            else
            {
                delta = -limitZoneRelief;
            }
        }
        State.limit = Mathf.Clamp(State.limit + delta, 0f, 100f);
        string hitKind = hit == LimitZone ? "limit" : (hit == MZone ? "M" : "none");
        Debug.Log(string.Format("[MRoute] {0} (Lv{1}) hit={2} limit {3:+0.#;-0.#;0} -> {4:0.#}", info.key, info.level, hitKind, delta, State.limit));
        if (MassageGaugeUI.Instance != null)
        {
            MassageGaugeUI.Instance.RefreshAll(false, duration);
        }
    }

    private void AddMGauge(float amount, float duration)
    {
        State.mGauge = Mathf.Max(0f, State.mGauge + amount);
        while (State.mGauge >= 100f)
        {
            State.mGauge -= 100f;
            DataManager.instance.nowPlayer.AddM(mPerFullGauge);
        }
        if (MassageGaugeUI.Instance == null)
        {
            return;
        }
        Action onLevelUp = () =>
        {
            if (uiManager != null)
            {
                uiManager.UpdateSM();
            }
        };
        MassageGaugeUI.Instance.AnimateLevelGauge(true, State.mGauge, amount, duration, onLevelUp);
    }

    private IEnumerator RebelRoutine(string part)
    {
        RageReaction rage = RageReaction.Instance;
        if (rage == null)
        {
            yield break;
        }
        string context = RageReaction.GetMassageContext(part);
        string lineKey = string.Format("mr_rebel_{0}", UnityEngine.Random.Range(1, 3));
        yield return rage.PlayAngry(context, lineKey);
        if (State.IsRageOver)
        {
            yield break;
        }
        float arousalT = Mathf.Clamp01(State.arousal / 100f);
        float properW = Mathf.Lerp(properWidth.x, properWidth.y, arousalT);
        float rest = 1f - properW;
        float mT = Mathf.Clamp01(DataManager.instance.nowPlayer.m / 100f);
        float harshW = Mathf.Lerp(harshShare.x, harshShare.y, mT) * rest;
        float weakW = rest - harshW;
        List<MTimingBar.Zone> zones = new List<MTimingBar.Zone>
        {
            new MTimingBar.Zone
            {
                start = 0f,
                end = weakW,
                color = weakColor,
                labelKey = "mr_zone_weak"
            },
            new MTimingBar.Zone
            {
                start = weakW,
                end = weakW + properW,
                color = properColor,
                labelKey = "mr_zone_proper"
            },
            new MTimingBar.Zone
            {
                start = weakW + properW,
                end = 1f,
                color = harshColor,
                labelKey = "mr_zone_harsh"
            }
        };
        yield return bar.Run(zones, suppressNeedleSpeed, "mr_suppress_title", needleSpeedVariance);
        int result = Mathf.Max(bar.Result, 0);
        string kind = result == Proper ? "proper" : (result == Harsh ? "harsh" : "weak");
        rage.ClearLines();
        rage.ShowPlayerLine(string.Format("mr_suppress_{0}_{1}", kind, UnityEngine.Random.Range(1, 3)));
        yield return rage.WaitLine();
        float drop = result == Proper ? successLimitDrop : failLimitDrop;
        State.limit = Mathf.Max(0f, State.limit - drop);
        AddMGauge(result == Proper ? successMGauge : failMGauge, 0.8f);
        if (MassageGaugeUI.Instance != null)
        {
            MassageGaugeUI.Instance.RefreshAll(false, limitDropSeconds);
        }
        Debug.Log(string.Format("[MRoute] Suppress: {0} -> limit {1:0.#}, M gauge {2:0.#}", kind, State.limit, State.mGauge));
        body.StopAnnoyed();
        body.PlayFaceOnceThenIdle(result == Proper ? "Flinch" : "Reject");
        rage.ClearLines();
        rage.ShowArinLine(string.Format("mr_suppress_{0}_reply_{1}", kind, UnityEngine.Random.Range(1, 3)));
        yield return rage.WaitLine();
        rage.ClearLines();
    }
}
