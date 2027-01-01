using System;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0x141ec4..0x1432c0).
	// The unresolved call target @1803EDE40 in Build is Mathf.RoundToInt(float)
	// (result used as int texture-rect width/height/x/y and threshold 1..254).
	[RequireComponent(typeof(Image))]
	public class MazePath : MonoBehaviour
	{
		[Tooltip("Screw this path belongs to (0 = top-left, 1 = top-right, 2 = bottom-left, 3 = bottom-right)")]
		public int screwIndex;

		[Tooltip("Goal marker. Drag it in the Scene view to move the goal")]
		public RectTransform goal;

		[Tooltip("Pixels with alpha above this count as path (0-1)")]
		[Range(0.05f, 0.95f)]
		public float alphaThreshold = 0.5f;

		private float[] _dist;

		private int _texW;

		private int _texH;

		private bool _built;

		private bool _valid;

		private Image _image;

		private RectTransform _rt;

		public RectTransform Rect
		{
			get
			{
				if (_rt != null)
				{
					return _rt;
				}
				Transform transform = base.transform;
				if (transform == null)
				{
					_rt = null;
					return null;
				}
				RectTransform rectTransform = transform as RectTransform;
				if (rectTransform == null)
				{
					return null;
				}
				_rt = rectTransform;
				return rectTransform;
			}
		}

		public float LocalUnitsPerPixel
		{
			get
			{
				Build();
				if (_texW > 0)
				{
					RectTransform rect = Rect;
					return rect.rect.width / (float)_texW;
				}
				return 1f;
			}
		}

		public void Build()
		{
			if (_built)
			{
				return;
			}
			_built = true;
			_image = GetComponent<Image>();
			Image image = _image;
			if (image.sprite != null)
			{
				Texture2D texture = image.sprite.texture;
				if (!texture.isReadable)
				{
					string text = name;
					string text2 = texture.name;
					Debug.LogError("[LockerMiniGame] " + text + ": texture '" + text2 + "' is not readable. Enable Read/Write in its import settings.", this);
					return;
				}
				Rect textureRect = image.sprite.textureRect;
				_texW = Mathf.RoundToInt(textureRect.width);
				_texH = Mathf.RoundToInt(textureRect.height);
				int num = Mathf.RoundToInt(textureRect.x);
				int num2 = Mathf.RoundToInt(textureRect.y);
				Color32[] pixels = texture.GetPixels32();
				int num3 = Mathf.Clamp(Mathf.RoundToInt(alphaThreshold * 255f), 1, 254);
				double[] array = new double[_texH * _texW];
				for (int i = 0; i < _texH; i++)
				{
					for (int j = 0; j < _texW; j++)
					{
						double num4 = 0.0;
						if (i != 0 && j != _texW - 1 && i != _texH - 1)
						{
							int num5 = (i + num2) * texture.width + num + j;
							num4 = ((pixels[num5].a > num3) ? 1E+20 : 0.0);
						}
						array[i * _texW + j] = num4;
					}
				}
				_dist = DistanceField(array, _texW, _texH);
				_valid = true;
				return;
			}
			string text3 = name;
			Debug.LogError("[LockerMiniGame] " + text3 + ": path sprite is missing.", this);
		}

		public bool IsSafe(RectTransform board, Vector2 boardLocal, float radiusPx)
		{
			Build();
			if (!_valid)
			{
				return true;
			}
			if (board == null)
			{
				return false;
			}
			Vector3 worldPoint = board.TransformPoint(new Vector3(boardLocal.x, boardLocal.y, 0f));
			RectTransform rect = Rect;
			if (rect == null)
			{
				return false;
			}
			Vector3 localPoint = rect.InverseTransformPoint(worldPoint);
			RectTransform rect2 = Rect;
			if (rect2 == null)
			{
				return false;
			}
			Rect rect3 = rect2.rect;
			float num = localPoint.x - rect3.xMin;
			float num2 = localPoint.y - rect3.yMin;
			float num3 = num / rect3.width;
			float num4 = num2 / rect3.height;
			float num5 = num3 * (float)_texW;
			float num6 = num4 * (float)_texH;
			double px = Math.Floor(num5);
			double py = Math.Floor(num6);
			if (px < 0.0 || py < 0.0 || !(px < (double)_texW) || !(py < (double)_texH))
			{
				return false;
			}
			float[] dist = _dist;
			if (_dist == null)
			{
				return false;
			}
			int num7 = (int)py * _texW + (int)px;
			return !(dist[num7] < radiusPx);
		}

		public Vector2 GoalLocal(RectTransform board)
		{
			if (goal == null)
			{
				return default(Vector2);
			}
			if (board == null)
			{
				return default(Vector2);
			}
			Vector3 position = goal.position;
			Vector3 vector = board.InverseTransformPoint(position);
			return new Vector2(vector.x, vector.y);
		}

		private static float[] DistanceField(double[] f, int w, int h)
		{
			int num = ((w > h) ? w : h);
			double[] array = new double[num];
			double[] array2 = new double[num];
			int[] v = new int[num];
			double[] z = new double[num + 1];
			for (int i = 0; i < w; i++)
			{
				for (int j = 0; j < h; j++)
				{
					array[j] = f[j * w + i];
				}
				Edt1D(array, h, array2, v, z);
				for (int k = 0; k < h; k++)
				{
					f[k * w + i] = array2[k];
				}
			}
			for (int l = 0; l < h; l++)
			{
				int num2 = l * w;
				for (int m = 0; m < w; m++)
				{
					array[m] = f[num2 + m];
				}
				Edt1D(array, w, array2, v, z);
				for (int n = 0; n < w; n++)
				{
					f[num2 + n] = array2[n];
				}
			}
			float[] array3 = new float[w * h];
			for (int num3 = 0; num3 < array3.Length; num3++)
			{
				array3[num3] = (float)Math.Sqrt(f[num3]);
			}
			return array3;
		}

		private static double Intersect(double[] f, int q, int p)
		{
			return (f[q] + (double)q * (double)q - (f[p] + (double)p * (double)p)) / (double)(2 * q - 2 * p);
		}

		private static void Edt1D(double[] f, int n, double[] d, int[] v, double[] z)
		{
			v[0] = 0;
			z[0] = -1E+30;
			z[1] = 1E+30;
			int num = 1;
			int num2 = 0;
			if (n > 1)
			{
				do
				{
					double num3 = Intersect(f, num, v[num2]);
					while (num3 <= z[num2])
					{
						num2--;
						num3 = Intersect(f, num, v[num2]);
					}
					num2++;
					v[num2] = num;
					z[num2] = num3;
					z[num2 + 1] = 1E+30;
					num++;
				}
				while (num < n);
			}
			else if (n <= 0)
			{
				return;
			}
			int num4 = 0;
			for (int i = 0; i < n; i++)
			{
				while (z[num4 + 1] <= (double)i)
				{
					num4++;
				}
				int num5 = i - v[num4];
				d[i] = (double)num5 * (double)num5 + f[v[num4]];
			}
		}
	}
}
