import wx
import wx.adv
from app_info import APP_AUTHOR, APP_DESCRIPTION, APP_LICENSE, APP_NAME, APP_VERSION, APP_WEBSITE


class AboutDialog(wx.Dialog):
    def __init__(self, parent, aria2_version=None):
        super().__init__(parent, title=_("About {app}").format(app=APP_NAME), size=(420, 360))
        self._aria2_version = aria2_version
        self._create_ui()

    def _create_ui(self):
        sizer = wx.BoxSizer(wx.VERTICAL)

        title = wx.StaticText(self, label=APP_NAME)
        font = title.GetFont()
        font.SetPointSize(18)
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        title.SetFont(font)
        sizer.Add(title, 0, wx.ALIGN_CENTER | wx.TOP, 20)

        version = wx.StaticText(self, label=_("Version {version}").format(version=APP_VERSION))
        sizer.Add(version, 0, wx.ALIGN_CENTER | wx.TOP, 5)

        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 15)

        desc = wx.StaticText(self, label=APP_DESCRIPTION)
        desc.Wrap(370)
        sizer.Add(desc, 0, wx.ALIGN_CENTER | wx.LEFT | wx.RIGHT, 20)

        if self._aria2_version:
            features = ", ".join(self._aria2_version.get("enabledFeatures", []))
            aria_label = _("aria2 {version}").format(version=self._aria2_version.get("version", "?"))
            aria_text = wx.StaticText(self, label=aria_label)
            sizer.Add(aria_text, 0, wx.ALIGN_CENTER | wx.TOP, 10)
            if features:
                feat_text = wx.StaticText(self, label=features)
                feat_text.Wrap(370)
                sizer.Add(feat_text, 0, wx.ALIGN_CENTER | wx.LEFT | wx.RIGHT | wx.TOP, 20)
        else:
            not_connected = wx.StaticText(self, label=_("(not connected to aria2)"))
            sizer.Add(not_connected, 0, wx.ALIGN_CENTER | wx.TOP, 10)

        author = wx.StaticText(self, label=_("By {author}").format(author=APP_AUTHOR))
        sizer.Add(author, 0, wx.ALIGN_CENTER | wx.TOP, 10)

        license_text = wx.StaticText(self, label=_("License: {license}").format(license=APP_LICENSE))
        sizer.Add(license_text, 0, wx.ALIGN_CENTER | wx.TOP, 5)

        website = wx.adv.HyperlinkCtrl(self, label=APP_WEBSITE, url=APP_WEBSITE)
        sizer.Add(website, 0, wx.ALIGN_CENTER | wx.TOP, 5)

        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 15)

        ok_btn = wx.Button(self, wx.ID_OK)
        sizer.Add(ok_btn, 0, wx.ALIGN_CENTER | wx.BOTTOM, 15)

        self.SetSizer(sizer)
