import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../services/analysis_api.dart';
import 'image_preview_screen.dart';

class AnalyzeHomeScreen extends StatefulWidget {
  const AnalyzeHomeScreen({super.key, this.imagePicker});

  final ImagePicker? imagePicker;

  @override
  State<AnalyzeHomeScreen> createState() => _AnalyzeHomeScreenState();
}

class _AnalyzeHomeScreenState extends State<AnalyzeHomeScreen> {
  late final ImagePicker _picker = widget.imagePicker ?? ImagePicker();
  bool _selectingImage = false;

  @override
  void initState() {
    super.initState();
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _selectImage(_recoverImage);
      });
    }
  }

  Future<(String, Uint8List)?> _recoverImage() async {
    final response = await _picker.retrieveLostData();
    if (response.exception case final error?) throw error;
    final files = response.files;
    return _readImage(files == null || files.isEmpty ? null : files.first);
  }

  Future<void> _pickImage(ImageSource source) => _selectImage(() async {
    final file = await _picker.pickImage(source: source);
    return _readImage(file);
  });

  Future<(String, Uint8List)?> _readImage(XFile? file) async {
    if (file == null || !mounted) return null;
    return (file.name, await file.readAsBytes());
  }

  Future<void> _selectImage(Future<(String, Uint8List)?> Function() select) async {
    if (_selectingImage) return;
    _selectingImage = true;
    try {
      final image = await select();
      if (!mounted || image == null) return;
      final (fileName, bytes) = image;
      if (bytes.isEmpty) {
        _showMessage('This image could not be read.');
        return;
      }
      if (AnalysisApi.imageSubtype(bytes) == null) {
        _showMessage('Choose a JPEG or PNG image.');
        return;
      }

      await Navigator.of(context).push<void>(
        MaterialPageRoute(
          builder: (_) => ImagePreviewScreen(fileName: fileName, imageBytes: bytes),
        ),
      );
    } on PlatformException catch (error) {
      if (!mounted) return;
      _showMessage(switch (error.code) {
        'camera_access_denied' || 'camera_access_restricted' =>
          'Camera access is unavailable. Check your device permissions.',
        'photo_access_denied' || 'photo_access_restricted' =>
          'Photo access is unavailable. Check your device permissions.',
        _ => 'Could not open the image. Please try again.',
      });
    } on Exception {
      if (mounted) _showMessage('Could not read the image. Please try again.');
    } finally {
      _selectingImage = false;
    }
  }

  Future<(String, Uint8List)> _loadSample(String fileName) async {
    try {
      final data = await rootBundle.load('$_sampleAssetDirectory/$fileName');
      return (fileName, Uint8List.sublistView(data));
    } on FlutterError {
      throw const FormatException('Sample image could not be loaded.');
    }
  }

  static const _sampleAssetDirectory = 'assets/images';

  static const Color orange = Color(0xFFA23A00);
  static const Color background = Color(0xFFFAF8FF);
  static const Color dark = Color(0xFF192033);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: background,
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 450),
            child: Column(
              children: [
                _buildHeader(),
                Expanded(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Fire & Smoke Detection',
                          style: TextStyle(
                            fontSize: 27,
                            fontWeight: FontWeight.bold,
                            color: dark,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Analyze images using AI-powered fire and smoke detection.',
                          style: TextStyle(
                            fontSize: 14,
                            color: Colors.black54,
                          ),
                        ),
                        const SizedBox(height: 24),
                        _buildUploadCard(),
                        const SizedBox(height: 24),
                        const Text(
                          'Try a Sample Image',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: dark,
                          ),
                        ),
                        const SizedBox(height: 14),
                        Row(
                          children: [
                            Expanded(
                              child: _buildSampleCard(
                                'Smoke',
                                'smoke1.jpg',
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: _buildSampleCard(
                                'Fire',
                                'fire1.jpg',
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: 20,
        vertical: 18,
      ),
      decoration: const BoxDecoration(
        color: Colors.white,
        border: Border(
          bottom: BorderSide(color: Color(0xFFEEEEEE)),
        ),
      ),
      child: const Row(
        children: [
          Icon(
            Icons.local_fire_department,
            color: orange,
            size: 30,
          ),
          SizedBox(width: 10),
          Text(
            'FireScope',
            style: TextStyle(
              fontSize: 23,
              fontWeight: FontWeight.bold,
              color: dark,
            ),
          ),
          Spacer(),
          Icon(Icons.notifications_none, color: dark),
        ],
      ),
    );
  }

  Widget _buildUploadCard() {
    return Container(
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(22),
        boxShadow: const [
          BoxShadow(
            color: Color(0x10000000),
            blurRadius: 18,
            offset: Offset(0, 5),
          ),
        ],
      ),
      child: Column(
        children: [
          Container(
            width: 78,
            height: 78,
            decoration: const BoxDecoration(
              color: Color(0xFFFFE9DC),
              shape: BoxShape.circle,
            ),
            child: const Icon(
              Icons.image_search,
              size: 40,
              color: orange,
            ),
          ),
          const SizedBox(height: 18),
          const Text(
            'Start a New Analysis',
            style: TextStyle(
              fontSize: 21,
              fontWeight: FontWeight.bold,
              color: dark,
            ),
          ),
          const SizedBox(height: 9),
          const Text(
            'Take a photo or upload an image to detect potential fire and smoke.',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 14,
              color: Colors.black54,
            ),
          ),
          const SizedBox(height: 24),
          SizedBox(
            width: double.infinity,
            height: 52,
            child: ElevatedButton.icon(
              onPressed: () => _pickImage(ImageSource.camera),
              icon: const Icon(Icons.camera_alt_outlined),
              label: const Text('Take Photo'),
              style: ElevatedButton.styleFrom(
                backgroundColor: orange,
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                ),
              ),
            ),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            height: 52,
            child: OutlinedButton.icon(
              onPressed: () => _pickImage(ImageSource.gallery),
              icon: const Icon(Icons.upload_file),
              label: const Text('Upload from Gallery'),
              style: OutlinedButton.styleFrom(
                foregroundColor: orange,
                side: const BorderSide(color: orange),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSampleCard(String title, String fileName) {
    return Material(
      color: const Color(0xFFFFE9DC),
      borderRadius: BorderRadius.circular(16),
      clipBehavior: Clip.antiAlias,
      child: Ink.image(
        image: AssetImage('$_sampleAssetDirectory/$fileName'),
        fit: BoxFit.cover,
        height: 125,
        child: InkWell(
          onTap: () => _selectImage(() => _loadSample(fileName)),
          child: Align(
            alignment: Alignment.bottomLeft,
            child: Ink(
              width: double.infinity,
              padding: const EdgeInsets.fromLTRB(12, 16, 12, 10),
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Color(0x00192033), Color(0xE6192033)],
                ),
              ),
              child: Text(
                title,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Colors.white,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }
}
