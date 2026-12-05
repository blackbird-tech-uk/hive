package com.blackbird.hiveagent

import android.Manifest
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.content.ContextCompat.startForegroundService
import androidx.lifecycle.viewmodel.compose.viewModel
import com.blackbird.hiveagent.service.CommandPollingService
import com.blackbird.hiveagent.ui.theme.HiveAgentTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(
        savedInstanceState: Bundle?,
    ) {
        super.onCreate(savedInstanceState)

        setContent {
            HiveAgentTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color =
                        MaterialTheme.colorScheme.background,
                ) {
                    HiveAgentScreen()
                }
            }
        }
    }
}

@Composable
fun HiveAgentScreen(
    hiveViewModel: HiveViewModel = viewModel(),
) {
    val uiState by
        hiveViewModel.uiState.collectAsState()

    val context = LocalContext.current

    val adminComponent = ComponentName(
        context,
        HiveDeviceAdminReceiver::class.java,
    )

    var isDeviceAdminActive by rememberSaveable {
        mutableStateOf(
            (context.getSystemService(
                android.content.Context.DEVICE_POLICY_SERVICE,
            ) as DevicePolicyManager).isAdminActive(adminComponent),
        )
    }

    val deviceAdminLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.StartActivityForResult(),
        ) {
            val policyManager =
                context.getSystemService(
                    android.content.Context.DEVICE_POLICY_SERVICE,
                ) as DevicePolicyManager

            isDeviceAdminActive =
                policyManager.isAdminActive(adminComponent)

            hiveViewModel.loadDevice()

            if (uiState.isEnrolled) {
                startForegroundService(
                    context,
                    Intent(
                        context,
                        CommandPollingService::class.java,
                    ),
                )
            }
        }

    val locationPermissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts
                .RequestPermission(),
        ) { }

    val notificationPermissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts
                .RequestPermission(),
        ) { }

    LaunchedEffect(Unit) {
        if (
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission
                    .ACCESS_FINE_LOCATION,
            ) != PackageManager
                .PERMISSION_GRANTED
        ) {
            locationPermissionLauncher.launch(
                Manifest.permission
                    .ACCESS_FINE_LOCATION,
            )
        }
    }

    LaunchedEffect(Unit) {
        if (
            Build.VERSION.SDK_INT >=
                Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS,
            ) != PackageManager.PERMISSION_GRANTED
        ) {
            notificationPermissionLauncher.launch(
                Manifest.permission.POST_NOTIFICATIONS,
            )
        }
    }

    LaunchedEffect(Unit) {
        hiveViewModel.loadDevice()
    }

    LaunchedEffect(uiState.isEnrolled) {
        val serviceIntent = Intent(
            context,
            CommandPollingService::class.java,
        )

        if (uiState.isEnrolled) {
            startForegroundService(
                context,
                serviceIntent,
            )
        } else {
            context.stopService(serviceIntent)
        }
    }

    when {
        uiState.isLoading -> {
            LoadingScreen()
        }

        uiState.isEnrolled &&
            uiState.device != null -> {
            EnrolledDeviceScreen(
                uiState = uiState,
                onRefresh =
                    hiveViewModel::loadDevice,
                onClearEnrolment =
                    hiveViewModel::clearEnrolment,
                isDeviceAdminActive =
                    isDeviceAdminActive,
                onActivateDeviceAdmin = {
                    val intent = Intent(
                        DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN,
                    ).apply {
                        putExtra(
                            DevicePolicyManager.EXTRA_DEVICE_ADMIN,
                            adminComponent,
                        )
                        putExtra(
                            DevicePolicyManager.EXTRA_ADD_EXPLANATION,
                            "Allow Hive to securely lock this managed device.",
                        )
                    }

                    deviceAdminLauncher.launch(intent)
                },            )
        }

        else -> {
            EnrolmentScreen(
    error = uiState.error,
    isEnrolling =
        uiState.isEnrolling,
    onEnrol =
        hiveViewModel::enrolDevice,
)
            
        }
    }
}

@Composable
private fun LoadingScreen() {
    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
        verticalArrangement =
            Arrangement.Center,
    ) {
        CircularProgressIndicator()

        Spacer(
            modifier =
                Modifier.height(16.dp),
        )

        Text("Connecting to Hiveâ€¦")
    }
}

@Composable
private fun EnrolmentScreen(
    error: String?,
    isEnrolling: Boolean,
    onEnrol: (
    enrollmentToken: String,
    assetId: String,
    serverUrl: String?,
) -> Unit,
) {
    var enrollmentToken by
        rememberSaveable {
            mutableStateOf("")
        }

    val context = LocalContext.current
    val detectedName = rememberSaveable {
        mutableStateOf(
            runCatching {
                Settings.Global.getString(context.contentResolver, "device_name")
                    ?.trim()
                    ?.takeIf { it.isNotBlank() && !it.equals(Build.MODEL, ignoreCase = true) }
                    ?.takeIf { it.matches(Regex("(?i)LB[0-9]+")) }
                    ?.uppercase()
            }.getOrNull().orEmpty(),
        )
    }.value

    var assetId by
        rememberSaveable {
            mutableStateOf(detectedName)
        }

    var showQrScanner by
        rememberSaveable {
            mutableStateOf(false)
        }

    var scannedServerUrl by
        rememberSaveable {
            mutableStateOf<String?>(null)
        }

    if (showQrScanner) {
        QrScannerScreen(
            onCodeScanned = { enrollment ->
                enrollmentToken =
                    enrollment.token

                scannedServerUrl =
                    enrollment.serverUrl

                showQrScanner = false
            },
            onCancel = {
                showQrScanner = false
            },
        )

        return
    }

    val canSubmit =
        enrollmentToken
            .trim()
            .length >= 10 &&
            assetId.isNotBlank() &&
            !isEnrolling

    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
        verticalArrangement =
            Arrangement.Center,
    ) {
        Text(
            text = "Hive Agent",
            style =
                MaterialTheme.typography
                    .headlineMedium,
        )

        Spacer(
            modifier =
                Modifier.height(8.dp),
        )

        Text(
            text =
                "Enrol this device into Hive.",
        )

        Spacer(
            modifier =
                Modifier.height(24.dp),
        )

        OutlinedTextField(
            value = enrollmentToken,
            onValueChange = {
                enrollmentToken =
                    it.uppercase()
            },
            label = {
                Text("Enrolment token")
            },
            modifier =
                Modifier.fillMaxWidth(),
            enabled = !isEnrolling,
            singleLine = true,
            keyboardOptions =
                KeyboardOptions(
                    capitalization =
                        KeyboardCapitalization
                            .Characters,
                ),
        )

        OutlinedButton(
            modifier =
                Modifier
                    .fillMaxWidth()
                    .padding(top = 10.dp),
            enabled = !isEnrolling,
            onClick = {
                showQrScanner = true
            },
        ) {
            Text("Scan enrollment QR")
        }

        if (!scannedServerUrl.isNullOrBlank()) {
            Text(
                text =
                    "QR server: $scannedServerUrl",
                modifier =
                    Modifier.padding(top = 8.dp),
                style =
                    MaterialTheme.typography
                        .bodySmall,
                color =
                    MaterialTheme.colorScheme
                        .onSurfaceVariant,
            )
        }

        Spacer(
            modifier =
                Modifier.height(16.dp),
        )

        OutlinedTextField(
            value = assetId,
            onValueChange = {
                assetId = it.uppercase()
            },
            label = {
                Text("Asset ID")
            },
            modifier =
                Modifier.fillMaxWidth(),
            enabled = !isEnrolling,
            singleLine = true,
            keyboardOptions =
                KeyboardOptions(
                    capitalization =
                        KeyboardCapitalization
                            .Characters,
                ),
        )

        Text(
            if (detectedName.isNotBlank())
                "Detected device name: $detectedName. Confirm it matches the asset label."
            else
                "No LiveBuzz asset name detected. Enter the asset ID from the scanner label.",
            style = MaterialTheme.typography.bodySmall,
        )

        Text(
            "After enrolment, HIVE will collect application inventory for provisioning review.",
            style = MaterialTheme.typography.bodySmall,
        )

        if (!error.isNullOrBlank()) {
            Spacer(
                modifier =
                    Modifier.height(16.dp),
            )

            Card(
                modifier =
                    Modifier.fillMaxWidth(),
            ) {
                Text(
                    text = error,
                    modifier =
                        Modifier.padding(16.dp),
                    color =
                        MaterialTheme.colorScheme
                            .error,
                )
            }
        }

        Spacer(
            modifier =
                Modifier.height(24.dp),
        )

        Button(
            onClick = {
                onEnrol(
    enrollmentToken,
    assetId,
    scannedServerUrl,
)
            },
            modifier =
                Modifier.fillMaxWidth(),
            enabled = canSubmit,
        ) {
            if (isEnrolling) {
                CircularProgressIndicator(
                    modifier =
                        Modifier.height(20.dp),
                    strokeWidth = 2.dp,
                )

                Spacer(
                    modifier =
                        Modifier.padding(
                            horizontal = 6.dp,
                        ),
                )

                Text("Enrollingâ€¦")
            } else {
                Text("Enrol device")
            }
        }
    }
}

@Composable
private fun EnrolledDeviceScreen(
    uiState: HiveUiState,
    onRefresh: () -> Unit,
    onClearEnrolment: () -> Unit,
    isDeviceAdminActive: Boolean,
    onActivateDeviceAdmin: () -> Unit,
) {
    val device =
        uiState.device ?: return

    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
        verticalArrangement =
            Arrangement.spacedBy(16.dp),
    ) {
        Text(
            text = "Hive Agent",
            style =
                MaterialTheme.typography
                    .headlineMedium,
        )

        Card(
            modifier =
                Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier =
                    Modifier.padding(16.dp),
                verticalArrangement =
                    Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = "Connected to Hive",
                    style =
                        MaterialTheme.typography
                            .titleMedium,
                )

                Text(
                    "Hive ID: ${device.hive_id}",
                )

                Text(
                    "Asset ID: ${device.asset_id}",
                )

                Text(
                    "Serial: ${device.serial_number}",
                )

                Text(
                    "Manufacturer: ${
                        device.manufacturer
                            ?: "Unknown"
                    }",
                )

                Text(
                    "Model: ${device.model}",
                )

                Text(
                    "Android: ${
                        device.android_version
                            ?: "Unknown"
                    }",
                )

                Text(
                    "Battery: ${
                        device.battery_level
                            ?.let { "$it%" }
                            ?: "Unknown"
                    }",
                )

                Text(
                    "Wi-Fi: ${
                        device.wifi_ssid
                            ?: "Unknown"
                    }",
                )

                Text(
                    "Last seen: ${
                        device.last_seen_at
                            ?: "Unknown"
                    }",
                )
            }
        }

        Card(
            modifier =
                Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier =
                    Modifier.padding(16.dp),
                verticalArrangement =
                    Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = "Device management",
                    style =
                        MaterialTheme.typography
                            .titleMedium,
                )

                Text(
                    if (isDeviceAdminActive) {
                        "Device Admin is active. Hive can use supported management controls such as remote screen lock."
                    } else {
                        "Device Admin is not active. Enable it to allow supported Hive management controls without factory resetting this device."
                    },
                )

                if (!isDeviceAdminActive) {
                    Button(
                        onClick = onActivateDeviceAdmin,
                        modifier =
                            Modifier.fillMaxWidth(),
                    ) {
                        Text("Activate Device Admin")
                    }
                } else {
                    Text(
                        text = "Device Admin active",
                        color =
                            MaterialTheme.colorScheme
                                .primary,
                    )
                }
            }
        }

        ProvisioningCard(device.id)

        DeviceMaintenanceCard()

        Button(
            onClick = onRefresh,
            modifier =
                Modifier.fillMaxWidth(),
        ) {
            Text("Refresh")
        }

        OutlinedButton(
            onClick =
                onClearEnrolment,
            modifier =
                Modifier.fillMaxWidth(),
        ) {
            Text(
                "Remove local enrolment",
            )
        }
    }
}



@Composable
private fun DeviceMaintenanceCard() {
    val context = LocalContext.current
    var error by rememberSaveable { mutableStateOf<String?>(null) }

    fun openUpdater(intent: Intent) {
        error = null
        try {
            context.startActivity(intent)
        } catch (_: android.content.ActivityNotFoundException) {
            error = "Update utility is unavailable on this device."
        } catch (_: SecurityException) {
            error = "Android does not permit HIVE to open this update utility."
        }
    }

    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("Device maintenance", style = MaterialTheme.typography.titleMedium)
            Text("Firmware: ${Build.DISPLAY}")
            Text("Security patch: ${Build.VERSION.SECURITY_PATCH.ifBlank { "Unknown" }}")
            Text("Open the vendor utilities to check available updates. HIVE does not install updates automatically.")
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    openUpdater(Intent(Intent.ACTION_MAIN).apply {
                        addCategory(Intent.CATEGORY_LAUNCHER)
                        setPackage("com.unitech.usus")
                    })
                },
            ) { Text("Application updates") }
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    openUpdater(Intent().setComponent(ComponentName(
                        "com.unitech.genericupdate",
                        "com.unitech.genericupdate.UpdateMainActivity",
                    )))
                },
            ) { Text("System and security updates") }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        }
    }
}


@Composable
private fun ProvisioningCard(deviceId: String) {
    val context = LocalContext.current
    var checks by androidx.compose.runtime.remember(deviceId) {
        mutableStateOf<List<Pair<String, String>>>(emptyList())
    }
    var message by androidx.compose.runtime.remember(deviceId) { mutableStateOf("Checking applications…") }
    var refresh by androidx.compose.runtime.remember(deviceId) { mutableStateOf(0) }
    LaunchedEffect(deviceId, refresh) {
        checks = emptyList()
        message = "Checking applications…"
        try {
            val storage = com.blackbird.hiveagent.data.local.TokenStorage(context)
            val token = storage.getDeviceToken() ?: error("Device credentials unavailable")
            val requirements = com.blackbird.hiveagent.data.network.ApiClient
                .create(storage.getServerUrl()).getProvisioning("Bearer $token")
            val pm = context.packageManager
            checks = requirements.map { requirement ->
                val state = try {
                    @Suppress("DEPRECATION")
                    val info = pm.getPackageInfo(requirement.package_name, 0)
                    @Suppress("DEPRECATION")
                    val code = if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()
                    val minimum = requirement.minimum_version_code
                    when {
                        info.applicationInfo?.enabled != true -> "Disabled or unverified"
                        minimum == null || minimum <= 0 || code <= 0 -> "Version not verified"
                        code < minimum -> "Update required"
                        else -> "Compliant"
                    }
                } catch (_: PackageManager.NameNotFoundException) {
                    "Missing or not visible"
                } catch (_: SecurityException) {
                    "Not verified"
                }
                requirement.package_name to state
            }
            message = if (checks.isEmpty()) "Profile unavailable" else
                "${checks.count { it.second == "Compliant" }} / ${checks.size} applications compliant"
        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            message = "Provisioning checks unavailable. Retry when connected."
        }
    }
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Application setup", style = MaterialTheme.typography.titleMedium)
            Text(message)
            checks.forEach { (name, state) -> Text("$name: $state") }
            OutlinedButton(onClick = { refresh += 1 }) { Text("Check applications again") }
        }
    }
}
