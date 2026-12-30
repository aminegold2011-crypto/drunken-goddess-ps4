using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using AnimationState = Spine.AnimationState;

public class StartManager : MonoBehaviour
{
	[SerializeField]
	private GameObject krLogo;

	[SerializeField]
	private GameObject enLogo;

	[SerializeField]
	private GameObject jpLogo;

	[SerializeField]
	private GameObject cnLogo;

	[SerializeField]
	private GameObject twLogo;

	[SerializeField]
	private GameObject krMenu;

	[SerializeField]
	private GameObject enMenu;

	[SerializeField]
	private GameObject jpMenu;

	[SerializeField]
	private GameObject cnMenu;

	[SerializeField]
	private GameObject twMenu;

	[SerializeField]
	private Slider BGMSlider;

	[SerializeField]
	private Slider SESlider;

	[SerializeField]
	private Slider VoiceSlider;

	[SerializeField]
	private SkeletonGraphic bgAnimation;

	private const int JAPANESE = 0;

	private const int ENGLISH = 1;

	private const int KOREAN = 2;

	private const int TRADITIONAL_CHINESE = 3;

	private const int SIMPLIFIED_CHINESE = 4;

	private void Start()
	{
		//IL_0064: Expected Obj, but got I4
		//IL_0095: Expected Obj, but got I4
		//IL_00c6: Expected Obj, but got I4
		//IL_00f7: Expected Obj, but got I4
		//IL_014b: Expected Obj, but got I4
		//IL_017c: Expected Obj, but got I4
		//IL_01ad: Expected Obj, but got I4
		//IL_01de: Expected Obj, but got I4
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A74EB]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		int num = PlayerPrefs.GetInt("Language", 0);
		bool active = num == 0;
		jpLogo.SetActive(active);
		object obj = num - 1;
		bool active2 = obj == null;
		enLogo.SetActive(active2);
		object obj2 = num - 2;
		bool active3 = obj2 == null;
		krLogo.SetActive(active3);
		object obj3 = num - 3;
		bool active4 = obj3 == null;
		twLogo.SetActive(active4);
		object obj4 = num - 4;
		bool active5 = obj4 == null;
		cnLogo.SetActive(active5);
		bool active6 = num == 0;
		jpMenu.SetActive(active6);
		object obj5 = num - 1;
		bool active7 = obj5 == null;
		enMenu.SetActive(active7);
		object obj6 = num - 2;
		bool active8 = obj6 == null;
		krMenu.SetActive(active8);
		object obj7 = num - 3;
		bool active9 = obj7 == null;
		twMenu.SetActive(active9);
		object obj8 = num - 4;
		bool active10 = obj8 == null;
		cnMenu.SetActive(active10);
		float value = PlayerPrefs.GetFloat("BGM", 0.5f);
		float value2 = PlayerPrefs.GetFloat("SE", 0.5f);
		float value3 = PlayerPrefs.GetFloat("Voice", 0.5f);
		BGMSlider.value = value;
		SESlider.value = value2;
		VoiceSlider.value = value3;
		AnimationState animationState = bgAnimation.AnimationState;
		TrackEntry trackEntry = animationState.SetAnimation(0, "start", loop: false);
		AnimationState animationState2 = bgAnimation.AnimationState;
		float delay = default;
		TrackEntry trackEntry2 = animationState2.AddAnimation(0, "start2", loop: false, delay);
		AnimationState animationState3 = bgAnimation.AnimationState;
		TrackEntry trackEntry3 = animationState3.AddAnimation(0, "start3", loop: true, delay);
	}

	private void SetActiveByLanguage(int language, GameObject jp, GameObject en, GameObject kr, GameObject tw, GameObject cn)
	{
		//IL_002f: Expected Obj, but got I4
		//IL_005e: Expected Obj, but got I4
		//IL_008d: Expected Obj, but got I4
		//IL_00bc: Expected Obj, but got I4
		bool active = language == 0;
		jp.SetActive(active);
		object obj = language - 1;
		bool active2 = obj == null;
		en.SetActive(active2);
		object obj2 = language - 2;
		bool active3 = obj2 == null;
		GameObject gameObject = default;
		gameObject.SetActive(active3);
		object obj3 = language - 3;
		bool active4 = obj3 == null;
		GameObject gameObject2 = default;
		gameObject2.SetActive(active4);
		object obj4 = language - 4;
		bool active5 = obj4 == null;
		GameObject gameObject3 = default;
		gameObject3.SetActive(active5);
	}
}
