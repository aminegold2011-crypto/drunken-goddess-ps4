using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[AddComponentMenu(null)]
	[DisallowMultipleComponent]
	public class BreathingMesh : BaseMeshEffect
	{
		private RectTransform _root;

		private float _bottom;

		private float _factor = 1f;

		public void Set(RectTransform root, float bottom, float factor)
		{
			if (root == _root && Mathf.Approximately(_bottom, bottom) && Mathf.Approximately(_factor, factor))
			{
				return;
			}
			_root = root;
			_bottom = bottom;
			_factor = factor;
			if (base.graphic != null)
			{
				base.graphic.SetVerticesDirty();
			}
		}

		public override void ModifyMesh(VertexHelper vh)
		{
			if (!base.IsActive() || _root == null || Mathf.Approximately(_factor, 1f))
			{
				return;
			}
			Matrix4x4 toRoot = _root.worldToLocalMatrix * base.transform.localToWorldMatrix;
			Matrix4x4 fromRoot = toRoot.inverse;
			int currentVertCount = vh.currentVertCount;
			UIVertex vertex = default(UIVertex);
			for (int i = 0; i < currentVertCount; i++)
			{
				vh.PopulateUIVertex(ref vertex, i);
				Vector3 position = toRoot.MultiplyPoint3x4(vertex.position);
				position.y = _bottom + (position.y - _bottom) * _factor;
				vertex.position = fromRoot.MultiplyPoint3x4(position);
				vh.SetUIVertex(vertex, i);
			}
		}
	}
}
