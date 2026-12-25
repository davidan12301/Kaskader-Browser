using System;
using System.Drawing;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Http.Json;
using System.Windows.Forms;

namespace Kaskader;

internal sealed partial class BrowserWindow
{
    private const string IdOrigin = "https://localhost:8443";
    private bool syncing;

    private async void SyncBookmarks()
    {
        if (syncing) return;
        using var dialog = new Form { Text = "Kaskader ID", ClientSize = new Size(470, 160),
            StartPosition = FormStartPosition.CenterParent };
        var code = new TextBox { UseSystemPasswordChar = true, Dock = DockStyle.Top, MaxLength = 32 };
        var accept = new Button { Text = "Combină marcajele", Dock = DockStyle.Bottom,
            Height = 44, DialogResult = DialogResult.OK };
        dialog.Controls.Add(code);
        dialog.Controls.Add(new Label { Dock = DockStyle.Top, Height = 76,
            Text = "Introdu codul din Kaskader ID · Marcaje. Toate adresele locale, inclusiv parametrii lor, vor fi trimise la " +
                   IdOrigin + ". Marcajele contului rămân pe dispozitiv după deconectare." });
        dialog.Controls.Add(accept);
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        if (!System.Text.RegularExpressions.Regex.IsMatch(code.Text, @"\A[A-Za-z0-9_-]{32}\z"))
        { MessageBox.Show("Cod invalid."); return; }

        var original = data.Bookmarks.ToArray();
        syncing = true;
        try
        {
            using var client = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
                { Timeout = TimeSpan.FromSeconds(15), MaxResponseContentBufferSize = 1048576 };
            client.DefaultRequestHeaders.Authorization = new("Bearer", code.Text);
            using var response = await client.PostAsJsonAsync(IdOrigin + "/sync/merge/", original.Select(e => e.Url));
            if (response.StatusCode == HttpStatusCode.Conflict)
            { MessageBox.Show("Limita de 100 de marcaje ar fi depășită."); return; }
            response.EnsureSuccessStatusCode();
            var urls = await response.Content.ReadFromJsonAsync<string[]>();
            if (IsDisposed) return;
            if (urls == null || urls.Length > 100 || urls.Any(u => !Https(u)) ||
                !original.SequenceEqual(data.Bookmarks) || original.Any(e => !urls.Contains(e.Url)))
                throw new InvalidOperationException();
            foreach (string url in urls.Distinct())
                if (!data.Bookmarks.Any(e => e.Url == url)) data.Bookmarks.Add(new Entry(url, url));
            Persist();
            if (Current.Home) RefreshHome();
            MessageBox.Show("Marcaje sincronizate.");
        }
        catch (Exception)
        { MessageBox.Show("Transfer incomplet. Verifică serverul HTTPS și generează un cod nou."); }
        finally { syncing = false; }
    }
}
