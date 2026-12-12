# chart configuration for gamedata project
import altair as alt


@alt.theme.register(name="publish", enable=False)
def publish_theme():
    return {
        "usermeta": {
            "embedOptions": {
                "actions": {
                    "export": True,
                    "source": False,
                    "compiled": False,
                    "editor": False,
                },
                "scaleFactor": 2,
            }
        },
        "config": {
            "timeFormat": "%Y-%m-%d",
            "axis": {
                "ticks": True,
                "grid": True,
                "labelFontSize": 11,
                "titleFontSize": 10,
                "gridOpacity": 0.7,
            },
            "axisX": {
                "labelAngle": 90,
            },
            # 色分けした際の項目
            "legend": {
                "labelFontSize": 12,
                "titleFontSize": 12,
            },
            # グラフ上部の文字
            "header": {
                "labelFontSize": 20,
                "titleFontSize": 20,
            },
            "text": {
                "fontSize": 10,
                "fontWeight": "bold",
                "opacity": 0.8,
                "limit": 130,
            },
            "line": {"strokeWidth": 2},
            "point": {"filled": True, "size": 80, "opacity": 0.7, "fillOpacity": 0.7},
            "title": {
                "fontSize": 12,
                "subtitleFontSize": 11,
            },
            # 図の大きさ
            "view": {"width": 760, "height": 380},
        },
    }


@alt.theme.register(name="edit", enable=True)
def edit_theme():
    return {
        "usermeta": {
            "embedOptions": {
                "actions": {
                    "export": True,
                    "source": False,
                    "compiled": False,
                    "editor": False,
                },
                "scaleFactor": 1,
            }
        },
        "config": {
            "timeFormat": "%Y-%m-%d",
            "axis": {
                "ticks": True,
                "grid": True,
                "labelFontSize": 12,
                "labelAngle": 0,
                "titleFontSize": 14,
                "gridOpacity": 0.7,
            },
            "axisX": {
                "labelAngle": 90,
            },
            # 色分けした際の項目
            "legend": {
                "labelFontSize": 14,
                "titleFontSize": 14,
            },
            # グラフ上部の文字
            "header": {
                "labelFontSize": 20,
                "titleFontSize": 25,
            },
            "text": {
                "fontSize": 10,
                "fontWeight": "bold",
                "opacity": 0.8,
                "limit": 150,
            },
            "line": {"strokeWidth": 2},
            "point": {"filled": True, "size": 90, "opacity": 0.7, "fillOpacity": 0.7},
            "title": {
                "fontSize": 14,
                "subtitleFontSize": 14,
            },
            # 図の大きさ
            "view": {
                "width": 900,
                "height": 480,
            },
        },
    }
