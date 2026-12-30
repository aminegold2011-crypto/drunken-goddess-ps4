using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

public class PlayerManager : MonoBehaviour
{
	[Header("Player Image List")]
	[Header("Lobby")]
	public List<MapPlayerData> lPlayers;

	[Header("Hall")]
	public List<MapPlayerData> hPlayers;

	[Header("LaundryRoom")]
	public List<MapPlayerData> lDPlayers;

	[Header("WL12")]
	public List<MapPlayerData> wl12Players;

	[Header("WL345")]
	public List<MapPlayerData> wl345Players;

	[Header("ML12")]
	public List<MapPlayerData> ml12Players;

	[Header("ML345")]
	public List<MapPlayerData> ml345Players;

	private Dictionary<string, Image> players;

	private Coroutine currentFadeCoroutine;

	private Image currentActivePlayer;

	private Image fadingToPlayer;

	public float fadeDuration;

	[Header("Other Script References")]
	[SerializeField]
	private SoundManager soundManager;

	private void Start()
	{
		InitializePlayers(lPlayers);
		InitializePlayers(hPlayers);
		InitializePlayers(lDPlayers);
		InitializePlayers(wl12Players);
		InitializePlayers(wl345Players);
		InitializePlayers(ml12Players);
		InitializePlayers(ml345Players);
		if (players.ContainsKey("L3"))
		{
			// HYPOTHESIS: Cpp2IL lost two virtual calls on players["L3"] before this
			// assignment (Indirect call +298 / +2A8); the final store to
			// currentActivePlayer is confirmed.
			currentActivePlayer = players["L3"];
		}
	}

	private void InitializePlayers(List<MapPlayerData> playerList)
	{
		if (playerList == null)
		{
			return;
		}
		foreach (MapPlayerData player in playerList)
		{
			if (player == null || player.playerImage == null || string.IsNullOrEmpty(player.key))
			{
				continue;
			}
			players[player.key] = player.playerImage;
			player.playerImage.gameObject.SetActive(value: true);
		}
	}

	public void ShowPlayer(string playerKey)
	{
		float seconds = ((fadeDuration < 0f) ? 0f : fadeDuration) + 0.05f;
		MapClickGuard.Hold(seconds);
		if (players.ContainsKey(playerKey))
		{
			if (currentFadeCoroutine != null)
			{
				StopCoroutine(currentFadeCoroutine);
				currentFadeCoroutine = null;
				FinishFade();
			}
			Image newPlayer = players[playerKey];
			if (currentActivePlayer != newPlayer)
			{
				soundManager.PlaySE(0);
				currentFadeCoroutine = StartCoroutine(FadeTransition(newPlayer, fadeDuration));
			}
		}
		else
		{
			string message = "Player key '" + playerKey + "' not found!";
			Debug.LogWarning(message);
		}
	}

	public IEnumerator WaitUntilArrived()
	{
		yield return null;
		while (currentFadeCoroutine != null)
		{
			yield return null;
		}
	}

	private void FinishFade()
	{
		if (fadingToPlayer != null)
		{
			if (currentActivePlayer != null && currentActivePlayer != fadingToPlayer)
			{
				Color color = currentActivePlayer.color;
				// HYPOTHESIS: lost alpha literal; old active image is hidden (alpha 0).
				currentActivePlayer.color = new Color(color.r, color.g, color.b, 0f);
			}
			Color color2 = fadingToPlayer.color;
			// HYPOTHESIS: lost alpha literal; new active image is shown (alpha 1).
			fadingToPlayer.color = new Color(color2.r, color2.g, color2.b, 1f);
			currentActivePlayer = fadingToPlayer;
			fadingToPlayer = null;
		}
	}

	private IEnumerator FadeTransition(Image newPlayer, float duration)
	{
		fadingToPlayer = newPlayer;
		float elapsed = 0f;
		// HYPOTHESIS: Cpp2IL lost the struct copies for Color fields; the literal
		// [181F44CC0] used when there is no active player is treated as Color.white.
		Color currentColor = ((currentActivePlayer != null) ? currentActivePlayer.color : Color.white);
		Color newColor = newPlayer.color;
		while (elapsed < duration)
		{
			elapsed += Time.deltaTime;
			float t = Mathf.Clamp01(elapsed / duration);
			if (currentActivePlayer != null)
			{
				currentActivePlayer.color = new Color(currentColor.r, currentColor.g, currentColor.b, 1f - t);
			}
			newPlayer.color = new Color(newColor.r, newColor.g, newColor.b, t);
			yield return null;
		}
		if (currentActivePlayer != null)
		{
			// HYPOTHESIS: lost channel stores; end of fade leaves old image at alpha 0.
			currentActivePlayer.color = new Color(currentColor.r, currentColor.g, currentColor.b, 0f);
		}
		// HYPOTHESIS: lost channel stores; end of fade leaves new image at alpha 1.
		newPlayer.color = new Color(newColor.r, newColor.g, newColor.b, 1f);
		currentActivePlayer = newPlayer;
		fadingToPlayer = null;
		currentFadeCoroutine = null;
	}

	public PlayerManager()
	{
		lPlayers = new List<MapPlayerData>();
		hPlayers = new List<MapPlayerData>();
		lDPlayers = new List<MapPlayerData>();
		wl12Players = new List<MapPlayerData>();
		wl345Players = new List<MapPlayerData>();
		ml12Players = new List<MapPlayerData>();
		ml345Players = new List<MapPlayerData>();
		players = new Dictionary<string, Image>();
		fadeDuration = 0.7f;
	}
}
