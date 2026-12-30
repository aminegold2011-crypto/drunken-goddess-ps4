using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class SimpleScript : MonoBehaviour
	{
		private TextMeshPro m_textMeshPro;

		private const string label = "The <#0050FF>count is: </color>{0:2}";

		private float m_frame;

		private void Start()
		{
			GameObject gameObject = base.gameObject;
			TextMeshPro textMeshPro = gameObject.AddComponent<TextMeshPro>();
			m_textMeshPro = textMeshPro;
			m_textMeshPro.autoSizeTextContainer = true;
			m_textMeshPro.fontSize = 48f;
			m_textMeshPro.alignment = TextAlignmentOptions.Center;
			m_textMeshPro.textWrappingMode = TextWrappingModes.NoWrap;
		}

		private void Update()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7514]");
			bool flag = (nint)0 != 0;
			SimpleScript simpleScript = this;
			if (!flag)
			{
				_ = 1;
				simpleScript = (SimpleScript)(object)"The <#0050FF>count is: </color>{0:2}";
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3B70");
			m_textMeshPro.SetText("The <#0050FF>count is: </color>{0:2}", m_frame);
			float deltaTime = Time.deltaTime;
			float frame = deltaTime + m_frame;
			m_frame = frame;
		}
	}
}
