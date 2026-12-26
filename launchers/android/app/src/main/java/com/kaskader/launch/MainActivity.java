package com.kaskader.launch;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

public final class MainActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        // Never forward an incoming URI, extras, or an account token.
        Uri address = Uri.parse(getString(R.string.address));
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, address).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException error) {
            Toast.makeText(this, "Instalează un browser pentru a deschide aplicația.", Toast.LENGTH_LONG).show();
        } finally {
            finish();
        }
    }
}
