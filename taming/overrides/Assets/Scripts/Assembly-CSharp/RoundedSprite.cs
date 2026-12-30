using UnityEngine;
using UnityEngine.UI;

public static class RoundedSprite
{
	private const int Radius = 32;

	private const float RingThickness = 6f;

	private const int Size = 66;

	private static Sprite filled;

	private static Sprite ring;

	public static Sprite Filled
	{
		get
		{
			if (filled != null)
			{
				return filled;
			}
			return filled = Create(0f);
		}
	}

	public static Sprite Ring
	{
		get
		{
			if (ring != null)
			{
				return ring;
			}
			return ring = Create(RingThickness);
		}
	}

	public static void Apply(Image image, float radius, bool ringOnly = false)
	{
		image.sprite = (ringOnly ? Ring : Filled);
		image.type = Image.Type.Sliced;
		image.pixelsPerUnitMultiplier = (float)Radius / radius;
	}

	private static Sprite Create(float ringThickness)
	{
		Texture2D texture2D = new Texture2D(Size, Size, TextureFormat.RGBA32, false);
		texture2D.wrapMode = TextureWrapMode.Clamp;
		texture2D.filterMode = FilterMode.Bilinear;
		for (int y = 0; y < Size; y++)
		{
			float py = (float)y + 0.5f;
			for (int x = 0; x < Size; x++)
			{
				float px = (float)x + 0.5f;
				float cx = Mathf.Clamp(px, (float)Radius, (float)(Size - Radius));
				float cy = Mathf.Clamp(py, (float)Radius, (float)(Size - Radius));
				float distance = Vector2.Distance(new Vector2(px, py), new Vector2(cx, cy));
				float alpha = Mathf.Clamp01((float)Radius - distance + 0.5f);
				if (ringThickness > 0f)
				{
					float innerAlpha = Mathf.Clamp01(distance - ((float)Radius - ringThickness) + 0.5f);
					alpha *= 1f - innerAlpha;
				}
				texture2D.SetPixel(x, y, new Color(1f, 1f, 1f, alpha));
			}
		}
		texture2D.Apply();
		return Sprite.Create(texture2D, new Rect(0f, 0f, (float)Size, (float)Size), new Vector2(0.5f, 0.5f), 100f, 0u, SpriteMeshType.FullRect, new Vector4((float)Radius, (float)Radius, (float)Radius, (float)Radius));
	}
}
