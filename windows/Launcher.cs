using System;
using System.Drawing;
using System.Windows.Forms;

namespace Kaskader;

internal sealed partial class BrowserWindow
{
    private static readonly (string Name, string Path)[] destinations = {
        ("Hub", "/"), ("Kaskader ID", "/id/"), ("Browser", "/apps/browser/"),
        ("Chat", "/apps/chat/"), ("Mail", "/apps/mail/"), ("Drive", "/apps/drive/"),
        ("Shorts", "/apps/shorts/"), ("Market", "/market/"), ("Marketplace", "/apps/market/"), ("AI", "/apps/ai/")
    };

    private void Launcher()
    {
        using var dialog = new Form {
            Text = "Aplicații Kaskader", ClientSize = new Size(540, 425),
            StartPosition = FormStartPosition.CenterParent, BackColor = bg, ForeColor = ink,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
            KeyPreview = true
        };
        dialog.KeyDown += (_, e) => { if (e.KeyCode == Keys.Escape) dialog.Close(); };
        var grid = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 5, Padding = new Padding(16)
        };
        grid.RowStyles.Add(new RowStyle(SizeType.Absolute, 58));
        for (int i = 0; i < 3; i++) {
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f / 3));
        }
        for (int i = 0; i < 4; i++) {
            grid.RowStyles.Add(new RowStyle(SizeType.Percent, 25));
        }
        var caption = new Label {
            Text = "KASKADER   /   Aplicații locale\n" + IdOrigin, ForeColor = accent,
            Font = new Font("Segoe UI", 11, FontStyle.Bold), Dock = DockStyle.Fill
        };
        grid.Controls.Add(caption, 0, 0);
        grid.SetColumnSpan(caption, 3);
        int index = 0;
        foreach (var destination in destinations) {
            var tile = Button(destination.Name, () => {
                if (tabs.TabCount >= 20) { MessageBox.Show("Maximum 20 de file."); return; }
                dialog.Close();
                NewTab();
                Open(IdOrigin + destination.Path);
            });
            tile.Font = new Font("Segoe UI", 12, FontStyle.Bold);
            tile.FlatAppearance.MouseOverBackColor = themeColors[data.Theme];
            if (index == 0) { tile.BackColor = accent; tile.ForeColor = bg; tile.FlatAppearance.MouseOverBackColor = ink; }
            grid.Controls.Add(tile, index % 3, 1 + index / 3);
            index++;
        }
        dialog.Controls.Add(grid);
        dialog.ShowDialog(this);
    }
}
