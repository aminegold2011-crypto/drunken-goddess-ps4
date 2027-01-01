using System;
using System.Reflection;
using System.Text.Json;
using UnityEngine;
using UnityEngine.UI;

class Program
{
    static void SetPrivate(object o, string name, object value)
    {
        o.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(o, value);
    }

    static ConfirmWindowManager Make(out GameObject window, out FadeInOut fade, out MapManager map)
    {
        var mgr = new ConfirmWindowManager();
        window = new GameObject("ConfirmWindow");
        window.SetActive(false);
        mgr.confirmWindow = window;
        mgr.oButton = new Button();
        mgr.xButton = new Button();
        mgr.confirmText = new Text();
        fade = new FadeInOut();
        map = new MapManager();
        SetPrivate(mgr, "fadeInOut", fade);
        SetPrivate(mgr, "mapManager", map);
        DataManager.instance = new DataManager();
        return mgr;
    }

    static object RunScenario(string name, int shopState, bool clickO)
    {
        var mgr = Make(out var window, out var fade, out var map);
        DataManager.instance.nowPlayer._shopState = shopState;
        DataManager.instance.nowPlayer.nextVisitScheduledByMassage = false;
        mgr.ShowGoHomeConfirm();
        string shownText = mgr.confirmText.text;
        bool openAfterShow = window.active;
        if (clickO) mgr.oButton.onClick.Invoke(); else mgr.xButton.onClick.Invoke();
        var result = new
        {
            scenario = name,
            shopStateBefore = shopState,
            clicked = clickO ? "O" : "X",
            dialogTextKey = shownText.Split('\n')[0],
            windowOpenAfterShow = openAfterShow,
            windowActiveAfterClick = window.active,
            shopStateAfterClick = DataManager.instance.nowPlayer._shopState,
            scheduledVisits = DataManager.instance.ScheduledVisits.ToArray(),
            nextVisitScheduledByMassageAfter = DataManager.instance.nowPlayer.nextVisitScheduledByMassage,
            loadedScenes = fade.LoadedScenes.ToArray(),
            mapEnterNightModeCalls = map.Calls.Count,
        };
        Console.WriteLine(JsonSerializer.Serialize(result));
        return result;
    }

    static void Main()
    {
        RunScenario("state0_clickO", 0, true);
        RunScenario("state0_clickX", 0, false);
        RunScenario("state1_clickO", 1, true);
        RunScenario("state1_clickX", 1, false);
    }
}
