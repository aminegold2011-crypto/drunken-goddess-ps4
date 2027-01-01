using System;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class ArinStandingLook : MonoBehaviour
	{
		public ArinController expressions;

		[Header("Layers")]
		public Image body;

		public Image bodyTied;

		public Image clothes;

		public Image gown;

		public Image hair;

		public Image mask;

		public Image hat;

		public Image sunglasses;

		[Tooltip("Second contempt overlay (Contempt2). Found by name under this object when empty.")]
		public Image contempt2;

		[Tooltip("Question mark beside the head (Question). Found by name under this object when empty.")]
		public Image question;

		[Tooltip("Outfit sprites 1-4 (spring, summer, autumn, winter)")]
		public Sprite[] outfits = new Sprite[4];

		[Tooltip("Outfit number (1-4) that comes with the sunglasses")]
		public int sunglassesOutfit = 2;

		[Header("Default face")]
		public int defaultEyebrow = 1;

		public int defaultEye = 1;

		public int defaultMouth = 1;

		public bool IsGown { get; private set; }

		public static int SeasonOutfit()
		{
			if (DataManager.instance == null)
			{
				return 2;
			}
			DataManager instance = DataManager.instance;
			if (instance.nowPlayer == null)
			{
				return 2;
			}
			PlayerData nowPlayer = instance.nowPlayer;
			if (nowPlayer.currentMonth >= 3 && nowPlayer.currentMonth <= 5)
			{
				return 1;
			}
			if (nowPlayer.currentMonth >= 6 && nowPlayer.currentMonth <= 8)
			{
				return 2;
			}
			if (nowPlayer.currentMonth >= 9 && nowPlayer.currentMonth <= 11)
			{
				return 3;
			}
			return 4;
		}

		public void ApplyDaily()
		{
			int outfit = SeasonOutfit();
			IsGown = false;
			if (body != null && !body.gameObject.activeSelf)
			{
				body.gameObject.SetActive(true);
			}
			if (bodyTied != null && bodyTied.gameObject.activeSelf)
			{
				bodyTied.gameObject.SetActive(false);
			}
			if (gown != null && gown.gameObject.activeSelf)
			{
				gown.gameObject.SetActive(false);
			}
			if (clothes != null && !clothes.gameObject.activeSelf)
			{
				clothes.gameObject.SetActive(true);
			}
			if (hair != null && !hair.gameObject.activeSelf)
			{
				hair.gameObject.SetActive(true);
			}
			if (clothes != null && outfits != null)
			{
				int index = outfit - 1;
				if (index < outfits.Length && outfits[index] != null)
				{
					clothes.sprite = outfits[index];
				}
			}
			if (hat != null && hat.gameObject.activeSelf)
			{
				hat.gameObject.SetActive(false);
			}
			if (mask != null && mask.gameObject.activeSelf)
			{
				mask.gameObject.SetActive(false);
			}
			Show(sunglasses, outfit == sunglassesOutfit);
			ResetFace();
		}

		public void ApplyGown()
		{
			IsGown = true;
			if (body != null && body.gameObject.activeSelf)
			{
				body.gameObject.SetActive(false);
			}
			if (bodyTied != null && !bodyTied.gameObject.activeSelf)
			{
				bodyTied.gameObject.SetActive(true);
			}
			if (gown != null && !gown.gameObject.activeSelf)
			{
				gown.gameObject.SetActive(true);
			}
			if (clothes != null && clothes.gameObject.activeSelf)
			{
				clothes.gameObject.SetActive(false);
			}
			if (hair != null && hair.gameObject.activeSelf)
			{
				hair.gameObject.SetActive(false);
			}
			if (hat != null && hat.gameObject.activeSelf)
			{
				hat.gameObject.SetActive(false);
			}
			if (mask != null && mask.gameObject.activeSelf)
			{
				mask.gameObject.SetActive(false);
			}
			if (sunglasses != null && sunglasses.gameObject.activeSelf)
			{
				sunglasses.gameObject.SetActive(false);
			}
			// HYPOTHESIS: the recovered IL ends ApplyGown at a decoder-lost call target (native 0x1804A5D80); ApplyDaily resets the face after its layer switches, so the gown path calls the same ResetFace.
			ResetFace();
		}

		public void SetHat(bool on)
		{
			Show(hat, on);
		}

		public void SetMask(bool on)
		{
			Show(mask, on);
		}

		public void SetSunglasses(bool on)
		{
			// HYPOTHESIS: the recovered IL body is a single decoder-lost call target (native 0x1804A6260); by symmetry with SetHat/SetMask and OpeningStageScript's Action<bool> binding it toggles the sunglasses layer with Show.
			Show(sunglasses, on);
		}

		public void ResetFace()
		{
			if (expressions != null)
			{
				expressions.SetExpression(defaultEyebrow, defaultEye, defaultMouth, false, false);
			}
			Image image = Child(ref contempt2, "Contempt2");
			if (image != null && image.gameObject.activeSelf)
			{
				image.gameObject.SetActive(false);
			}
			Image image2 = Child(ref question, "Question");
			if (image2 != null && image2.gameObject.activeSelf)
			{
				image2.gameObject.SetActive(false);
			}
		}

		public void SetFace(int eyebrow, int eye, int mouth, bool blush = false, bool contempt = false, bool contempt2 = false, bool question = false)
		{
			if (expressions != null)
			{
				// HYPOTHESIS: the recovered IL passes two uninitialised bool locals to SetExpression; the method's blush/contempt parameters are the only matching sources, so they are forwarded.
				expressions.SetExpression(eyebrow, eye, mouth, blush, contempt);
			}
			// HYPOTHESIS: the lifted ref arguments (byte offsets 104 and 112) are the contempt2 and question fields, and the contempt2 parameter (shadowing the field) drives the Contempt2 overlay.
			Show(Child(ref this.contempt2, "Contempt2"), contempt2);
			Image questionImage = Child(ref this.question, "Question");
			// HYPOTHESIS: the recovered IL loses the final Show call's jump target (native 0x1804A6260) right after fetching the Question image; symmetry with the Contempt2 overlay and the question parameter restores it.
			Show(questionImage, question);
		}

		private Image Contempt2()
		{
			return Child(ref contempt2, "Contempt2");
		}

		private Image Question()
		{
			return Child(ref question, "Question");
		}

		private Image Child(ref Image field, string name)
		{
			if (field == null)
			{
				Transform transform = base.transform;
				if (transform != null)
				{
					Transform child = transform.Find(name);
					if (child != null)
					{
						// HYPOTHESIS: the lifted IL loads the found Image into a local instead of storing through the Image& parameter; the ref parameter exists to cache the lookup in the field.
						field = child.GetComponent<Image>();
					}
				}
			}
			return field;
		}

		private static void Show(Image img, bool on)
		{
			if (img != null && img.gameObject.activeSelf != on)
			{
				img.gameObject.SetActive(on);
			}
		}
	}
}
