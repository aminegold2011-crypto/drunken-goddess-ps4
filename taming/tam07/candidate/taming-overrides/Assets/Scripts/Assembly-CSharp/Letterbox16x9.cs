using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

[DefaultExecutionOrder(10000)]
public class Letterbox16x9 : MonoBehaviour
{
	private const float TargetAspect = 1.7777778f;

	private static Letterbox16x9 instance;

	private readonly Dictionary<Canvas, RectTransform> frames = new Dictionary<Canvas, RectTransform>();

	private readonly HashSet<Camera> cameras = new HashSet<Camera>();

	private readonly List<Canvas> deadCanvases = new List<Canvas>();

	private Canvas barsCanvas;

	private RectTransform barA;

	private RectTransform barB;

	private Rect viewport;

	private int lastWidth;

	private int lastHeight;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
	private static void Boot()
	{
		GameObject gameObject = new GameObject("Letterbox16x9");
		UnityEngine.Object.DontDestroyOnLoad(gameObject);
		instance = gameObject.AddComponent<Letterbox16x9>();
		instance.BuildBars();
		instance.UpdateViewport();
		SceneManager.sceneLoaded += OnSceneLoaded;
	}

	private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
	{
		instance.Scan();
	}

	public static Transform ContentRoot(Transform canvasRoot)
	{
		if (canvasRoot != null && instance != null)
		{
			Canvas component = canvasRoot.GetComponent<Canvas>();
			if (component != null)
			{
				instance.Wrap(component);
				if (instance.frames.TryGetValue(component, out RectTransform value) && value != null)
				{
					return value;
				}
			}
		}
		return canvasRoot;
	}

	public static Canvas MainCanvas()
	{
		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		for (int i = 0; i < array.Length; i++)
		{
			Canvas canvas = array[i];
			if (!canvas.isRootCanvas || canvas.renderMode != RenderMode.ScreenSpaceOverlay)
			{
				continue;
			}
			if (instance != null && canvas == instance.barsCanvas)
			{
				continue;
			}
			CanvasScaler component = canvas.GetComponent<CanvasScaler>();
			if (component != null && component.uiScaleMode == CanvasScaler.ScaleMode.ScaleWithScreenSize)
			{
				return canvas;
			}
		}
		return null;
	}

	private void LateUpdate()
	{
		if (Screen.width != lastWidth || Screen.height != lastHeight)
		{
			UpdateViewport();
			foreach (Camera camera in cameras)
			{
				if (camera != null)
				{
					camera.rect = viewport;
				}
			}
		}
		Scan();
		foreach (KeyValuePair<Canvas, RectTransform> frame2 in frames)
		{
			Canvas key = frame2.Key;
			RectTransform value = frame2.Value;
			if (key != null && value != null)
			{
				if (key.transform.childCount > 1)
				{
					MoveChildren(key.transform, value);
				}
				Fit(key, value);
			}
			else if (key != null)
			{
				deadCanvases.Add(key);
			}
		}
		foreach (Canvas deadCanvas in deadCanvases)
		{
			frames.Remove(deadCanvas);
		}
		deadCanvases.Clear();
		cameras.RemoveWhere((Camera c) => c == null);
	}

	private void Scan()
	{
		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		for (int i = 0; i < array.Length; i++)
		{
			Wrap(array[i]);
		}
		Camera[] allCameras = Camera.allCameras;
		for (int j = 0; j < allCameras.Length; j++)
		{
			Camera camera = allCameras[j];
			if (camera.targetTexture == null && !cameras.Contains(camera))
			{
				Rect rect = camera.rect;
				if (rect.xMin == 0f && rect.yMin == 0f && rect.width == 1f && rect.height == 1f)
				{
					cameras.Add(camera);
					camera.rect = viewport;
				}
			}
		}
	}

	private void Wrap(Canvas canvas)
	{
		if (canvas == null || canvas == barsCanvas)
		{
			return;
		}
		if (canvas.renderMode != RenderMode.ScreenSpaceOverlay)
		{
			return;
		}
		Transform transform = canvas.transform;
		if (transform == null)
		{
			return;
		}
		Transform parent = transform.parent;
		if (parent != null)
		{
			Transform transform2 = canvas.transform;
			if (transform2 == null)
			{
				return;
			}
			Transform parent2 = transform2.parent;
			if (parent2 == null || parent2.GetComponentInParent<Canvas>(includeInactive: true) != null)
			{
				return;
			}
		}
		if (frames.TryGetValue(canvas, out RectTransform value) && value != null)
		{
			return;
		}
		GameObject gameObject = new GameObject("Frame16x9", new Type[1] { typeof(RectTransform) });
		RectTransform component = gameObject.GetComponent<RectTransform>();
		component.SetParent(canvas.transform, worldPositionStays: false);
		Vector2 vector = new Vector2(0.5f, 0.5f);
		component.pivot = vector;
		component.anchorMax = vector;
		component.anchorMin = vector;
		component.anchoredPosition = new Vector2(0.5f, 0.5f);
		component.gameObject.layer = canvas.gameObject.layer;
		MoveChildren(canvas.transform, component);
		frames[canvas] = component;
		Fit(canvas, component);
	}

	private static void MoveChildren(Transform canvas, RectTransform frame)
	{
		List<Transform> list = new List<Transform>();
		foreach (Transform item in canvas)
		{
			if (item != frame)
			{
				list.Add(item);
			}
		}
		foreach (Transform item2 in list)
		{
			item2.SetParent(frame, worldPositionStays: false);
		}
	}

	private static void Fit(Canvas canvas, RectTransform frame)
	{
		if (canvas == null)
		{
			return;
		}
		float num = 1920f;
		CanvasScaler component = canvas.GetComponent<CanvasScaler>();
		if (component != null && component.uiScaleMode == CanvasScaler.ScaleMode.ScaleWithScreenSize)
		{
			num = component.referenceResolution.x;
		}
		float num2 = num / TargetAspect;
		Transform transform = canvas.transform;
		RectTransform rectTransform = transform as RectTransform;
		if (rectTransform == null)
		{
			return;
		}
		Rect rect = rectTransform.rect;
		if (rect.width <= 0f || rect.height <= 0f)
		{
			return;
		}
		float num3 = rect.width / num;
		float num4 = rect.height / num2;
		Vector2 sizeDelta;
		if (num3 > num4)
		{
			sizeDelta = new Vector2(num * num4, num2 * num4);
		}
		else
		{
			sizeDelta = new Vector2(num * num3, num2 * num3);
		}
		frame.sizeDelta = sizeDelta;
		frame.localScale = Vector3.one;
	}

	private void UpdateViewport()
	{
		int num = Screen.width;
		int num2 = Screen.height;
		lastWidth = num;
		lastHeight = num2;
		float num3 = ((num2 > 0) ? ((float)num / (float)num2) : TargetAspect);
		if (num3 > TargetAspect)
		{
			float width = TargetAspect / num3;
			viewport = new Rect((1f - width) * 0.5f, 0f, width, 1f);
		}
		else
		{
			float height = num3 / TargetAspect;
			viewport = new Rect(0f, (1f - height) * 0.5f, 1f, height);
		}
		if (barA != null)
		{
			if (viewport.xMin > 0f)
			{
				barA.anchorMin = new Vector2(0f, 0f);
				barA.anchorMax = new Vector2(viewport.xMin, 1f);
				barB.anchorMin = new Vector2(viewport.xMax, 0f);
				barB.anchorMax = new Vector2(1f, 1f);
			}
			else
			{
				barA.anchorMin = new Vector2(0f, 0f);
				barA.anchorMax = new Vector2(1f, viewport.yMin);
				barB.anchorMin = new Vector2(0f, viewport.yMax);
				barB.anchorMax = new Vector2(1f, 1f);
			}
			barB.offsetMax = Vector2.zero;
			barB.offsetMin = Vector2.zero;
			barA.offsetMax = Vector2.zero;
			barA.offsetMin = Vector2.zero;
		}
	}

	private void BuildBars()
	{
		Type[] components = new Type[3]
		{
			typeof(RectTransform),
			typeof(Canvas),
			typeof(GraphicRaycaster)
		};
		GameObject gameObject = new GameObject("Bars", components);
		gameObject.transform.SetParent(base.transform, worldPositionStays: false);
		barsCanvas = gameObject.GetComponent<Canvas>();
		barsCanvas.renderMode = RenderMode.ScreenSpaceOverlay;
		barsCanvas.sortingOrder = 32767;
		barA = NewBar("BarA", gameObject.transform);
		barB = NewBar("BarB", gameObject.transform);
	}

	private static RectTransform NewBar(string name, Transform parent)
	{
		Type[] components = new Type[2]
		{
			typeof(RectTransform),
			typeof(Image)
		};
		GameObject gameObject = new GameObject(name, components);
		gameObject.transform.SetParent(parent, worldPositionStays: false);
		Image component = gameObject.GetComponent<Image>();
		component.color = Color.black;
		return (RectTransform)gameObject.transform;
	}
}
