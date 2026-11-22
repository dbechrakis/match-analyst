import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle

from core.data import PITCH_LENGTH, PITCH_WIDTH
from core.xg_model import predict_xg

HOME_COLOR = "#1f77b4"
AWAY_COLOR = "#d62728"
LINE_COLOR = "#555555"


def match_shots(shots, match_id, model):
    """Shots of one match with an `xg` column, sorted by minute.

    `shots` comes from core.data.load_shots(). Penalties are not shots in this
    table (they are a different Wyscout event), so they are not drawn.
    """
    df = shots[shots["match_id"] == match_id].sort_values("minute").copy()
    df["xg"] = predict_xg(model, df) if len(df) else []
    return df.reset_index(drop=True)


def draw_pitch(ax):
    length, width = PITCH_LENGTH, PITCH_WIDTH
    style = {"fill": False, "edgecolor": LINE_COLOR, "linewidth": 1.2}
    ax.add_patch(Rectangle((0, 0), length, width, **style))
    ax.plot([length / 2] * 2, [0, width], color=LINE_COLOR, linewidth=1.2)
    ax.add_patch(Circle((length / 2, width / 2), 9.15, **style))
    for x0_box, x0_six in ((0, 0), (length - 16.5, length - 5.5)):
        ax.add_patch(Rectangle((x0_box, (width - 40.32) / 2), 16.5, 40.32, **style))
        ax.add_patch(Rectangle((x0_six, (width - 18.32) / 2), 5.5, 18.32, **style))
    ax.set_xlim(-2, length + 2)
    ax.set_ylim(-2, width + 2)
    ax.set_aspect("equal")
    ax.axis("off")


def _to_metres(df, mirror):
    x = df["x"].to_numpy(dtype=float) * PITCH_LENGTH / 100
    y = df["y"].to_numpy(dtype=float) * PITCH_WIDTH / 100
    return (PITCH_LENGTH - x, PITCH_WIDTH - y) if mirror else (x, y)


def shot_map(df, home, away):
    """Both teams on one pitch: home attacks right, away is mirrored to attack left.

    `df` is the output of match_shots; `home` and `away` are (team_id, name).
    Marker area = xG, filled dark-edged circle = goal.
    """
    fig = Figure(figsize=(10, 6.8))
    ax = fig.subplots()
    draw_pitch(ax)
    handles = []
    for (team_id, name), color, mirror in ((home, HOME_COLOR, False), (away, AWAY_COLOR, True)):
        team = df[df["team_id"] == team_id]
        x, y = _to_metres(team, mirror)
        is_goal = team["is_goal"].to_numpy() == 1
        size = 40 + 700 * team["xg"].to_numpy()
        ax.scatter(x[~is_goal], y[~is_goal], s=size[~is_goal], facecolor=color,
                   alpha=0.35, edgecolor=color, linewidth=1.2)
        ax.scatter(x[is_goal], y[is_goal], s=size[is_goal], facecolor=color,
                   edgecolor="black", linewidth=1.8, zorder=3)
        label = f"{name}: {team['xg'].sum():.2f} xG, {int(is_goal.sum())} goals, {len(team)} shots"
        handles.append(Line2D([], [], marker="o", linestyle="", color=color, label=label))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=2, frameon=False)
    ax.set_title(f"{home[1]} (attacks right) vs {away[1]} (attacks left)\n"
                 "marker size = xG, dark outline = goal (penalties not shown)", fontsize=11)
    return fig


def cumulative_xg(df, team_id, end_minute):
    """Step-function data: minutes and running xG total of one team."""
    team = df[df["team_id"] == team_id].sort_values("minute")
    minutes = np.concatenate([[0.0], team["minute"].to_numpy(dtype=float), [float(end_minute)]])
    values = np.concatenate([[0.0], team["xg"].cumsum().to_numpy()])
    return minutes, np.append(values, values[-1])


def xg_timeline(df, home, away):
    """Cumulative xG per team over match minutes, with goals marked."""
    end = max(90, int(np.ceil(df["minute"].max()))) if len(df) else 90
    fig = Figure(figsize=(10, 4))
    ax = fig.subplots()
    for (team_id, name), color in ((home, HOME_COLOR), (away, AWAY_COLOR)):
        minutes, values = cumulative_xg(df, team_id, end)
        ax.step(minutes, values, where="post", color=color, linewidth=2,
                label=f"{name}: {values[-1]:.2f} xG")
        team = df[df["team_id"] == team_id].sort_values("minute")
        goal = team["is_goal"].to_numpy() == 1
        ax.scatter(team["minute"].to_numpy(dtype=float)[goal], values[1:-1][goal], s=90,
                   facecolor=color, edgecolor="black", linewidth=1.5, zorder=3)
    ax.axvline(45, color=LINE_COLOR, linestyle=":", linewidth=1)
    ax.set_xlim(0, end)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Minute")
    ax.set_ylabel("Cumulative xG")
    ax.set_title("xG timeline (dark-outlined dots = goals, penalties not shown)", fontsize=11)
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.25)
    return fig
