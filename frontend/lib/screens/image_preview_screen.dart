
import 'dart:typed_data';
import 'package:material_ui/material_ui.dart';

import '../models/analysis_history.dart';
import '../services/analysis_api.dart';
import 'fire_detected_screen.dart';
import 'no_fire_screen.dart';

class ImagePreviewScreen extends StatefulWidget {
  final Uint8List? imageBytes;
  final String fileName;
  final AnalysisApi api;

  const ImagePreviewScreen({
    super.key,
    this.imageBytes,
    this.fileName = 'Selected Image',
    this.api = const AnalysisApi(),
  });

  @override
  State<ImagePreviewScreen> createState() => _ImagePreviewScreenState();
}

class _ImagePreviewScreenState extends State<ImagePreviewScreen> {
  bool _analyzing = false;

  Future<void> _analyze() async {
    if (_analyzing) return;
    final bytes = widget.imageBytes;
    if (bytes == null) {
      showMessage('Select an image before starting the analysis.');
      return;
    }
    setState(() => _analyzing = true);
    try {
      final result = await widget.api.analyze(
        imageBytes: bytes,
        fileName: widget.fileName,
      );
      if (!mounted) return;
      final entry = SavedAnalysis(
        result: result,
        imageBytes: bytes,
        fileName: widget.fileName,
      );
      Navigator.of(context).pushReplacement<void, void>(
        MaterialPageRoute(builder: (_) => entry.isAlert
            ? FireDetectedScreen(analysis: entry)
            : NoFireScreen(analysis: entry)),
      );
    } on AnalysisApiException catch (error) {
      if (mounted) showMessage(error.message);
    } finally {
      if (mounted) setState(() => _analyzing = false);
    }
  }
  static const Color orange = Color(0xFFA23A00);
  static const Color background = Color(0xFFFAF8FF);
  static const Color dark = Color(0xFF131B2E);
  static const Color lightBlue = Color(0xFFF2F3FF);

  void showMessage(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  void goBack() {
    if (Navigator.of(context).canPop()) {
      Navigator.of(context).pop();
    } else {
      showMessage('Return to the Analyze page to select an image.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: background,
      appBar: AppBar(
        backgroundColor: background,
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back, color: dark),
          onPressed: goBack,
        ),
        title: const Row(
          children: [
            Icon(Icons.local_fire_department, color: orange),
            SizedBox(width: 10),
            Text(
              'Incident Details',
              style: TextStyle(
                color: dark,
                fontWeight: FontWeight.bold,
                fontSize: 20,
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: CircleAvatar(
              backgroundColor: orange,
              child: Icon(Icons.person_outline, color: Colors.white),
            ),
          ),
        ],
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                buildVerificationHeader(),
                const SizedBox(height: 16),
                buildImagePreview(),
                const SizedBox(height: 18),
                buildInformationCards(),
                const SizedBox(height: 18),
                buildInformationPanel(),
                const SizedBox(height: 28),
                buildActionButtons(),
                const SizedBox(height: 30),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget buildVerificationHeader() {
    return Row(
      children: [
        const CircleAvatar(
          radius: 5,
          backgroundColor: orange,
        ),
        const SizedBox(width: 8),
        const Expanded(
          child: Text(
            'INPUT VERIFICATION',
            style: TextStyle(
              color: dark,
              fontSize: 12,
              fontWeight: FontWeight.bold,
              letterSpacing: 1,
            ),
          ),
        ),
      ],
    );
  }

  Widget buildImagePreview() {
    return ClipRRect(
      borderRadius: BorderRadius.circular(20),
      child: AspectRatio(
        aspectRatio: 4 / 3,
        child: Stack(
          fit: StackFit.expand,
          children: [
            Container(
              color: const Color(0xFF283044),
              child: widget.imageBytes != null
                  ? Image.memory(
                      widget.imageBytes!,
                      fit: BoxFit.contain,
                      errorBuilder: (_, _, _) => const Center(
                        child: Text(
                          'This image could not be displayed.',
                          style: TextStyle(color: Colors.white),
                        ),
                      ),
                    )
                  : const Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                          Icons.image_outlined,
                          color: Colors.white70,
                          size: 70,
                        ),
                        SizedBox(height: 10),
                        Text(
                          'Image Preview',
                          style: TextStyle(
                            color: Colors.white70,
                            fontSize: 16,
                          ),
                        ),
                      ],
                    ),
            ),
            Positioned(
              top: 14,
              left: 14,
              right: 14,
              child: Row(
                children: [
                  Flexible(
                    child: buildImageLabel(
                      Icons.image_outlined,
                      widget.fileName,
                    ),
                  ),
                  const SizedBox(width: 8),
                  buildImageLabel(
                    Icons.visibility_outlined,
                    'PREVIEW',
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget buildImageLabel(IconData icon, String text) {
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: 10,
        vertical: 7,
      ),
      decoration: BoxDecoration(
        color: const Color(0xE6283044),
        borderRadius: BorderRadius.circular(25),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            icon,
            color: const Color(0xFFFFB598),
            size: 15,
          ),
          const SizedBox(width: 6),
          Flexible(
            child: Text(
              text,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 11,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget buildInformationCards() {
    return Row(
      children: [
        Expanded(
          child: buildDetailCard(
            Icons.aspect_ratio,
            'Resolution',
            'Pending',
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: buildDetailCard(
            Icons.wb_sunny_outlined,
            'Lighting',
            'Not assessed',
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: buildDetailCard(
            Icons.center_focus_strong,
            'Target Field',
            'Not assessed',
          ),
        ),
      ],
    );
  }

  Widget buildDetailCard(
    IconData icon,
    String title,
    String value,
  ) {
    return Container(
      padding: const EdgeInsets.symmetric(
        vertical: 13,
        horizontal: 5,
      ),
      decoration: BoxDecoration(
        color: lightBlue,
        borderRadius: BorderRadius.circular(15),
      ),
      child: Column(
        children: [
          Icon(icon, color: orange, size: 20),
          const SizedBox(height: 5),
          Text(
            title,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 11,
              color: Color(0xFF5A4138),
            ),
          ),
          const SizedBox(height: 5),
          Text(
            value,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 11,
              color: dark,
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }

  Widget buildInformationPanel() {
    return Container(
      padding: const EdgeInsets.all(17),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        boxShadow: const [
          BoxShadow(
            color: Color(0x09000000),
            blurRadius: 8,
            offset: Offset(0, 3),
          ),
        ],
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              color: const Color(0xFFFFDBCE),
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Icon(
              Icons.verified_outlined,
              color: orange,
            ),
          ),
          const SizedBox(width: 12),
          const Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Image Ready for Review',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: dark,
                  ),
                ),
                SizedBox(height: 6),
                Text(
                  'Review your selected image before sending it for analysis.',
                  style: TextStyle(
                    fontSize: 12,
                    color: Color(0xFF5A4138),
                    height: 1.5,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget buildActionButtons() {
    return Column(
      children: [
        SizedBox(
          width: double.infinity,
          height: 56,
          child: ElevatedButton.icon(
            onPressed: _analyzing ? null : _analyze,
            icon: _analyzing
                ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.local_fire_department, size: 24),
            label: Text(
              _analyzing ? 'Analyzing Image…' : 'Analyze Image',
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
              ),
            ),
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
            onPressed: goBack,
            icon: const Icon(Icons.camera_alt_outlined),
            label: const Text(
              'Retake Photo',
              style: TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.bold,
              ),
            ),
            style: OutlinedButton.styleFrom(
              backgroundColor: Colors.white,
              foregroundColor: dark,
              side: BorderSide.none,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
            ),
          ),
        ),
      ],
    );
  }
}
