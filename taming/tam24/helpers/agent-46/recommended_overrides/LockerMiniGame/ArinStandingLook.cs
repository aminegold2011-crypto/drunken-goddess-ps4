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
			// HYPOTHESIS: the recovered IL (RVA 0x13471c) ends at IL_048b with a
			// decompiler-issue note for "Invalid instruction: 828 ... Jump target not
			// found in method: 0x1804A5D80" followed by a synthetic `newobj NRE; throw`
			// (IL_049f-04a4); the real tail call is lost. ApplyDaily resets the face
			// after its layer switches, so the gown path calls the same ResetFace.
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
			// HYPOTHESIS / IL-LOSS: raw IL (RVA 0x2667, 11 bytes) is only a
			// decompiler-issue note ("Invalid instruction: 2 Invalid \"Jump target
			// not found in method: 0x1804A6260\"") + ret; the body is fully lost. By
			// symmetry with SetHat/SetMask and OpeningStageScript's Action<bool>
			// binding it toggles the sunglasses layer with Show.
			Show(sunglasses, on);
		}

		public void ResetFace()
		{
			if (expressions != null)
			{
				// HYPOTHESIS: raw IL (RVA 0x134c34, IL_0046-004a) loads two bool locals
				// (loc 4, loc 5) that are never assigned anywhere in the method; the
				// only source for those SetExpression arguments is the default false
				// state (ILSpy lifts them as `default`), so both are passed as false.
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
				// Raw IL RVA 0x135064: IL_002d-0033 reads base.transform and
				// IL_0037-004a branches to the synthetic NullReferenceException
				// exit (IL_00ce newobj NRE; ret) when it is null, so the original
				// dereferenced base.transform directly; IL_0054-0061 calls
				// Transform.Find(name) and IL_006a-0087 returns field (null) when
				// the child is missing.
				Transform child = base.transform.Find(name);
				if (child != null)
				{
					// HYPOTHESIS: IL_00ae-00c3 calls GetComponent<Image>() but stores
					// the result into a local ref (stloc 12 = Image&) instead of
					// through the field argument. Caching the found component in the
					// ref field is the only reason Child takes `ref Image`, so the
					// lost stind.ref is restored here.
					field = child.GetComponent<Image>();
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
