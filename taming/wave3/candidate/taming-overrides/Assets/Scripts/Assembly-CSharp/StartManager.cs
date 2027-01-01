using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;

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
		int num = PlayerPrefs.GetInt("Language", 0);
		bool active = num == 0;
		jpLogo.SetActive(active);
		enLogo.SetActive(num == 1);
		krLogo.SetActive(num == 2);
		twLogo.SetActive(num == 3);
		cnLogo.SetActive(num == 4);
		jpMenu.SetActive(num == 0);
		enMenu.SetActive(num == 1);
		krMenu.SetActive(num == 2);
		twMenu.SetActive(num == 3);
		cnMenu.SetActive(num == 4);
		float bGMVolume = PlayerPrefs.GetFloat("BGM", 0.5f);
		float sEVolume = PlayerPrefs.GetFloat("SE", 0.5f);
		float voiceVolume = PlayerPrefs.GetFloat("Voice", 0.5f);
		BGMSlider.value = bGMVolume;
		SESlider.value = sEVolume;
		VoiceSlider.value = voiceVolume;
		Spine.AnimationState animationState = bgAnimation.AnimationState;
		animationState.SetAnimation(0, "start", loop: false);
		Spine.AnimationState animationState2 = bgAnimation.AnimationState;
		animationState2.AddAnimation(0, "start2", loop: false, 0f);
		Spine.AnimationState animationState3 = bgAnimation.AnimationState;
		animationState3.AddAnimation(0, "start3", loop: true, 0f);
	}

	private void SetActiveByLanguage(int language, GameObject jp, GameObject en, GameObject kr, GameObject tw, GameObject cn)
	{
		jp.SetActive(language == 0);
		en.SetActive(language == 1);
		kr.SetActive(language == 2);
		tw.SetActive(language == 3);
		cn.SetActive(language == 4);
	}
}
