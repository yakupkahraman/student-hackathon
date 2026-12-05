import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_tr.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('tr')];

  /// No description provided for @appTitle.
  ///
  /// In tr, this message translates to:
  /// **'Myosa'**
  String get appTitle;

  /// No description provided for @genericError.
  ///
  /// In tr, this message translates to:
  /// **'Bir şey ters gitti. Tekrar deneyin.'**
  String get genericError;

  /// No description provided for @loginTitle.
  ///
  /// In tr, this message translates to:
  /// **'Hesabınızla giriş yapın'**
  String get loginTitle;

  /// No description provided for @loginEmail.
  ///
  /// In tr, this message translates to:
  /// **'E-posta'**
  String get loginEmail;

  /// No description provided for @loginPassword.
  ///
  /// In tr, this message translates to:
  /// **'Şifre'**
  String get loginPassword;

  /// No description provided for @loginSubmit.
  ///
  /// In tr, this message translates to:
  /// **'Giriş yap'**
  String get loginSubmit;

  /// No description provided for @loginError.
  ///
  /// In tr, this message translates to:
  /// **'Giriş yapılamadı. E-posta ve şifreyi kontrol edin.'**
  String get loginError;

  /// No description provided for @profileMissing.
  ///
  /// In tr, this message translates to:
  /// **'Bu hesaba bağlı bir Myosa profili bulunamadı.'**
  String get profileMissing;

  /// No description provided for @signOut.
  ///
  /// In tr, this message translates to:
  /// **'Çıkış yap'**
  String get signOut;

  /// No description provided for @noPatient.
  ///
  /// In tr, this message translates to:
  /// **'Bu hesaba bağlı bir hasta bulunamadı.'**
  String get noPatient;

  /// No description provided for @add.
  ///
  /// In tr, this message translates to:
  /// **'Ekle'**
  String get add;

  /// No description provided for @save.
  ///
  /// In tr, this message translates to:
  /// **'Kaydet'**
  String get save;

  /// No description provided for @send.
  ///
  /// In tr, this message translates to:
  /// **'Gönder'**
  String get send;

  /// No description provided for @delete.
  ///
  /// In tr, this message translates to:
  /// **'Sil'**
  String get delete;

  /// No description provided for @levelYellow.
  ///
  /// In tr, this message translates to:
  /// **'Bilgi'**
  String get levelYellow;

  /// No description provided for @levelOrange.
  ///
  /// In tr, this message translates to:
  /// **'Dikkat'**
  String get levelOrange;

  /// No description provided for @levelRed.
  ///
  /// In tr, this message translates to:
  /// **'Acil'**
  String get levelRed;

  /// No description provided for @patientGreeting.
  ///
  /// In tr, this message translates to:
  /// **'Merhaba {ad}! Bir şey sormak istersen Konuş düğmesine bas.'**
  String patientGreeting(String ad);

  /// No description provided for @patientTalk.
  ///
  /// In tr, this message translates to:
  /// **'Konuş'**
  String get patientTalk;

  /// No description provided for @patientListening.
  ///
  /// In tr, this message translates to:
  /// **'Dinliyorum'**
  String get patientListening;

  /// No description provided for @patientListeningHint.
  ///
  /// In tr, this message translates to:
  /// **'Seni dinliyorum, konuşabilirsin.'**
  String get patientListeningHint;

  /// No description provided for @patientThinking.
  ///
  /// In tr, this message translates to:
  /// **'Bir bakayım…'**
  String get patientThinking;

  /// No description provided for @patientThinkingFiller.
  ///
  /// In tr, this message translates to:
  /// **'Hmm, bir bakayım…'**
  String get patientThinkingFiller;

  /// No description provided for @patientAiError.
  ///
  /// In tr, this message translates to:
  /// **'Şu an cevap veremiyorum. {kisi} arayalım mı?'**
  String patientAiError(String kisi);

  /// No description provided for @patientAiErrorNoContact.
  ///
  /// In tr, this message translates to:
  /// **'Şu an cevap veremiyorum. Biraz sonra tekrar deneyelim.'**
  String get patientAiErrorNoContact;

  /// No description provided for @patientMicError.
  ///
  /// In tr, this message translates to:
  /// **'Seni duyamadım. Mikrofon izni gerekiyor.'**
  String get patientMicError;

  /// No description provided for @patientCall.
  ///
  /// In tr, this message translates to:
  /// **'{kisi} ara'**
  String patientCall(String kisi);

  /// No description provided for @patientFamily.
  ///
  /// In tr, this message translates to:
  /// **'Yakınını'**
  String get patientFamily;

  /// No description provided for @patientEmergency.
  ///
  /// In tr, this message translates to:
  /// **'ACİL'**
  String get patientEmergency;

  /// No description provided for @patientEmergencyHold.
  ///
  /// In tr, this message translates to:
  /// **'Acil yardım için düğmeyi 2 saniye basılı tut.'**
  String get patientEmergencyHold;

  /// No description provided for @patientEmergencyStarted.
  ///
  /// In tr, this message translates to:
  /// **'Yardım çağrıldı'**
  String get patientEmergencyStarted;

  /// No description provided for @patientAreYouOk.
  ///
  /// In tr, this message translates to:
  /// **'İyi misin?'**
  String get patientAreYouOk;

  /// No description provided for @patientImOk.
  ///
  /// In tr, this message translates to:
  /// **'İyiyim'**
  String get patientImOk;

  /// No description provided for @patientNeedHelp.
  ///
  /// In tr, this message translates to:
  /// **'Yardım lazım'**
  String get patientNeedHelp;

  /// No description provided for @patientHelpComing.
  ///
  /// In tr, this message translates to:
  /// **'{kisi} haberdar edildi. Sakin ol, yanındayım.'**
  String patientHelpComing(String kisi);

  /// No description provided for @patientHelpQuestion.
  ///
  /// In tr, this message translates to:
  /// **'Yakınlarına ulaşamadım. Acil yardımı arayalım mı?'**
  String get patientHelpQuestion;

  /// No description provided for @patientYesCall.
  ///
  /// In tr, this message translates to:
  /// **'Evet, ara'**
  String get patientYesCall;

  /// No description provided for @patientNo.
  ///
  /// In tr, this message translates to:
  /// **'Hayır, iyiyim'**
  String get patientNo;

  /// No description provided for @patientEmergencyIntro.
  ///
  /// In tr, this message translates to:
  /// **'Telefonu açan kişiye şunu oku:'**
  String get patientEmergencyIntro;

  /// No description provided for @patientEmergencyScript.
  ///
  /// In tr, this message translates to:
  /// **'Adım {ad}. Adresim {adres}.'**
  String patientEmergencyScript(String ad, String adres);

  /// No description provided for @patientEmergencyNoAddress.
  ///
  /// In tr, this message translates to:
  /// **'kayıtlı değil'**
  String get patientEmergencyNoAddress;

  /// No description provided for @patientCallEmergency.
  ///
  /// In tr, this message translates to:
  /// **'Acil yardımı ara ({numara})'**
  String patientCallEmergency(String numara);

  /// No description provided for @patientMedDue.
  ///
  /// In tr, this message translates to:
  /// **'{etiket} zamanı. İçtin mi?'**
  String patientMedDue(String etiket);

  /// No description provided for @patientMedTaken.
  ///
  /// In tr, this message translates to:
  /// **'İçtim'**
  String get patientMedTaken;

  /// No description provided for @patientMedSaved.
  ///
  /// In tr, this message translates to:
  /// **'Tamam, {etiket} kaydedildi. Teşekkürler.'**
  String patientMedSaved(String etiket);

  /// No description provided for @patientMedAlreadyTaken.
  ///
  /// In tr, this message translates to:
  /// **'{etiket} bugün zaten içildi (saat {saat}). Tekrar içmene gerek yok.'**
  String patientMedAlreadyTaken(String etiket, String saat);

  /// No description provided for @patientNoPlan.
  ///
  /// In tr, this message translates to:
  /// **'Bugün başka plan yok.'**
  String get patientNoPlan;

  /// No description provided for @patientNextPlan.
  ///
  /// In tr, this message translates to:
  /// **'Sıradaki: {saat} {baslik}'**
  String patientNextPlan(String saat, String baslik);

  /// No description provided for @reminderMedTitle.
  ///
  /// In tr, this message translates to:
  /// **'İlaç zamanı'**
  String get reminderMedTitle;

  /// No description provided for @reminderMedBody.
  ///
  /// In tr, this message translates to:
  /// **'{etiket} zamanı geldi.'**
  String reminderMedBody(String etiket);

  /// No description provided for @reminderPlanTitle.
  ///
  /// In tr, this message translates to:
  /// **'Yaklaşan plan'**
  String get reminderPlanTitle;

  /// No description provided for @reminderPlanBody.
  ///
  /// In tr, this message translates to:
  /// **'{saat}: {baslik}'**
  String reminderPlanBody(String saat, String baslik);

  /// No description provided for @caregiverHomeTitle.
  ///
  /// In tr, this message translates to:
  /// **'{ad} bugün'**
  String caregiverHomeTitle(String ad);

  /// No description provided for @tabStatus.
  ///
  /// In tr, this message translates to:
  /// **'Durum'**
  String get tabStatus;

  /// No description provided for @tabAlerts.
  ///
  /// In tr, this message translates to:
  /// **'Uyarılar'**
  String get tabAlerts;

  /// No description provided for @tabMap.
  ///
  /// In tr, this message translates to:
  /// **'Harita'**
  String get tabMap;

  /// No description provided for @tabAsk.
  ///
  /// In tr, this message translates to:
  /// **'Sor'**
  String get tabAsk;

  /// No description provided for @tabMore.
  ///
  /// In tr, this message translates to:
  /// **'Daha fazla'**
  String get tabMore;

  /// No description provided for @moreTimeline.
  ///
  /// In tr, this message translates to:
  /// **'Zaman çizelgesi'**
  String get moreTimeline;

  /// No description provided for @moreCalendar.
  ///
  /// In tr, this message translates to:
  /// **'Takvim'**
  String get moreCalendar;

  /// No description provided for @moreMedication.
  ///
  /// In tr, this message translates to:
  /// **'İlaçlar'**
  String get moreMedication;

  /// No description provided for @moreNotes.
  ///
  /// In tr, this message translates to:
  /// **'Notlar'**
  String get moreNotes;

  /// No description provided for @moreMessages.
  ///
  /// In tr, this message translates to:
  /// **'Mesaj bırak'**
  String get moreMessages;

  /// No description provided for @moreReports.
  ///
  /// In tr, this message translates to:
  /// **'Raporlar'**
  String get moreReports;

  /// No description provided for @moreDemo.
  ///
  /// In tr, this message translates to:
  /// **'Demo paneli'**
  String get moreDemo;

  /// No description provided for @statusEmergencyActive.
  ///
  /// In tr, this message translates to:
  /// **'Acil durum sürüyor'**
  String get statusEmergencyActive;

  /// No description provided for @statusNoOpenAlerts.
  ///
  /// In tr, this message translates to:
  /// **'Açık uyarı yok.'**
  String get statusNoOpenAlerts;

  /// No description provided for @statusLocation.
  ///
  /// In tr, this message translates to:
  /// **'Konum'**
  String get statusLocation;

  /// No description provided for @statusUnknown.
  ///
  /// In tr, this message translates to:
  /// **'Bilinmiyor'**
  String get statusUnknown;

  /// No description provided for @statusInZone.
  ///
  /// In tr, this message translates to:
  /// **'Güvenli bölgede'**
  String get statusInZone;

  /// No description provided for @statusOutOfZone.
  ///
  /// In tr, this message translates to:
  /// **'Güvenli bölge dışında'**
  String get statusOutOfZone;

  /// No description provided for @statusLastSignal.
  ///
  /// In tr, this message translates to:
  /// **'Telefondan son sinyal'**
  String get statusLastSignal;

  /// No description provided for @statusBattery.
  ///
  /// In tr, this message translates to:
  /// **'Pil'**
  String get statusBattery;

  /// No description provided for @statusMedsToday.
  ///
  /// In tr, this message translates to:
  /// **'Bugünkü ilaçlar'**
  String get statusMedsToday;

  /// No description provided for @medEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Tanımlı ilaç saati yok.'**
  String get medEmpty;

  /// No description provided for @medNotTaken.
  ///
  /// In tr, this message translates to:
  /// **'Henüz teyit edilmedi'**
  String get medNotTaken;

  /// No description provided for @medTakenAt.
  ///
  /// In tr, this message translates to:
  /// **'{saat} · {kaynak}'**
  String medTakenAt(String saat, String kaynak);

  /// No description provided for @medSourceCaregiver.
  ///
  /// In tr, this message translates to:
  /// **'Refakatçi verdi'**
  String get medSourceCaregiver;

  /// No description provided for @medSourceButton.
  ///
  /// In tr, this message translates to:
  /// **'Düğmeyle teyit'**
  String get medSourceButton;

  /// No description provided for @medSourceVoice.
  ///
  /// In tr, this message translates to:
  /// **'Sesle teyit'**
  String get medSourceVoice;

  /// No description provided for @medGive.
  ///
  /// In tr, this message translates to:
  /// **'Verdim'**
  String get medGive;

  /// No description provided for @medAlreadyTaken.
  ///
  /// In tr, this message translates to:
  /// **'Bu doz bugün zaten kaydedilmiş.'**
  String get medAlreadyTaken;

  /// No description provided for @medNoDoseInfo.
  ///
  /// In tr, this message translates to:
  /// **'Myosa ilaç adı ve doz tutmaz; yalnızca saatlerin teyit edilip edilmediğini izler.'**
  String get medNoDoseInfo;

  /// No description provided for @medTakenShort.
  ///
  /// In tr, this message translates to:
  /// **'Alındı · {saat}'**
  String medTakenShort(String saat);

  /// No description provided for @medNotConfirmed.
  ///
  /// In tr, this message translates to:
  /// **'Teyit edilmedi'**
  String get medNotConfirmed;

  /// No description provided for @justNow.
  ///
  /// In tr, this message translates to:
  /// **'Az önce'**
  String get justNow;

  /// No description provided for @minutesAgo.
  ///
  /// In tr, this message translates to:
  /// **'{n} dk önce'**
  String minutesAgo(int n);

  /// No description provided for @hoursAgo.
  ///
  /// In tr, this message translates to:
  /// **'{n} saat önce'**
  String hoursAgo(int n);

  /// No description provided for @alertsEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Henüz uyarı yok.'**
  String get alertsEmpty;

  /// No description provided for @alertStatusNew.
  ///
  /// In tr, this message translates to:
  /// **'Yeni'**
  String get alertStatusNew;

  /// No description provided for @alertStatusSeen.
  ///
  /// In tr, this message translates to:
  /// **'Görüldü'**
  String get alertStatusSeen;

  /// No description provided for @alertStatusTaken.
  ///
  /// In tr, this message translates to:
  /// **'Üstlenildi'**
  String get alertStatusTaken;

  /// No description provided for @alertStatusResolved.
  ///
  /// In tr, this message translates to:
  /// **'Çözüldü'**
  String get alertStatusResolved;

  /// No description provided for @alertDetailTitle.
  ///
  /// In tr, this message translates to:
  /// **'Uyarı'**
  String get alertDetailTitle;

  /// No description provided for @alertSourceRule.
  ///
  /// In tr, this message translates to:
  /// **'Kural'**
  String get alertSourceRule;

  /// No description provided for @alertSourceAi.
  ///
  /// In tr, this message translates to:
  /// **'Yapay zekâ'**
  String get alertSourceAi;

  /// No description provided for @alertEvidence.
  ///
  /// In tr, this message translates to:
  /// **'Kanıt'**
  String get alertEvidence;

  /// No description provided for @alertTakeOver.
  ///
  /// In tr, this message translates to:
  /// **'Ben ilgileniyorum'**
  String get alertTakeOver;

  /// No description provided for @alertTakenOverInfo.
  ///
  /// In tr, this message translates to:
  /// **'Üstlendiniz. Diğer refakatçiler bilgilendirildi.'**
  String get alertTakenOverInfo;

  /// No description provided for @alertFeedbackTitle.
  ///
  /// In tr, this message translates to:
  /// **'Bu uyarı doğru muydu?'**
  String get alertFeedbackTitle;

  /// No description provided for @alertCorrect.
  ///
  /// In tr, this message translates to:
  /// **'Doğru uyarı'**
  String get alertCorrect;

  /// No description provided for @alertNormal.
  ///
  /// In tr, this message translates to:
  /// **'Normaldi'**
  String get alertNormal;

  /// No description provided for @alertNoteHint.
  ///
  /// In tr, this message translates to:
  /// **'Not (isteğe bağlı)'**
  String get alertNoteHint;

  /// No description provided for @alertFeedbackSaved.
  ///
  /// In tr, this message translates to:
  /// **'Teşekkürler, kaydedildi.'**
  String get alertFeedbackSaved;

  /// No description provided for @mapNoLocation.
  ///
  /// In tr, this message translates to:
  /// **'Henüz konum bilgisi yok.'**
  String get mapNoLocation;

  /// No description provided for @chatEmpty.
  ///
  /// In tr, this message translates to:
  /// **'{ad} hakkında soru sorun. Örneğin: Bugün nasıldı?'**
  String chatEmpty(String ad);

  /// No description provided for @chatUnavailable.
  ///
  /// In tr, this message translates to:
  /// **'Myosa şu an cevap veremiyor.'**
  String get chatUnavailable;

  /// No description provided for @chatHint.
  ///
  /// In tr, this message translates to:
  /// **'Bir soru yazın'**
  String get chatHint;

  /// No description provided for @timelineEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Henüz olay yok.'**
  String get timelineEmpty;

  /// No description provided for @timelineAlert.
  ///
  /// In tr, this message translates to:
  /// **'Uyarı'**
  String get timelineAlert;

  /// No description provided for @timelineTalk.
  ///
  /// In tr, this message translates to:
  /// **'Konuşma'**
  String get timelineTalk;

  /// No description provided for @timelineZone.
  ///
  /// In tr, this message translates to:
  /// **'Bölge değişimi'**
  String get timelineZone;

  /// No description provided for @timelineMed.
  ///
  /// In tr, this message translates to:
  /// **'İlaç'**
  String get timelineMed;

  /// No description provided for @calendarEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Yaklaşan plan yok.'**
  String get calendarEmpty;

  /// No description provided for @calendarTitleField.
  ///
  /// In tr, this message translates to:
  /// **'Başlık'**
  String get calendarTitleField;

  /// No description provided for @calendarPlaceField.
  ///
  /// In tr, this message translates to:
  /// **'Yer (isteğe bağlı)'**
  String get calendarPlaceField;

  /// No description provided for @notesExplain.
  ///
  /// In tr, this message translates to:
  /// **'Notlar Myosa\'nın günlük düzeni anlamasına yardım eder.'**
  String get notesExplain;

  /// No description provided for @notesEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Henüz not yok.'**
  String get notesEmpty;

  /// No description provided for @notesHint.
  ///
  /// In tr, this message translates to:
  /// **'Örn. Salı günleri pazara gider.'**
  String get notesHint;

  /// No description provided for @messagesExplain.
  ///
  /// In tr, this message translates to:
  /// **'Bıraktığınız mesajı Myosa uygun bir anda {ad} için sesli okur.'**
  String messagesExplain(String ad);

  /// No description provided for @messagesEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Henüz mesaj yok.'**
  String get messagesEmpty;

  /// No description provided for @messageDelivered.
  ///
  /// In tr, this message translates to:
  /// **'İletildi · {zaman}'**
  String messageDelivered(String zaman);

  /// No description provided for @messagePending.
  ///
  /// In tr, this message translates to:
  /// **'İletilmeyi bekliyor'**
  String get messagePending;

  /// No description provided for @messagesHint.
  ///
  /// In tr, this message translates to:
  /// **'Mesajınızı yazın'**
  String get messagesHint;

  /// No description provided for @reportCreate.
  ///
  /// In tr, this message translates to:
  /// **'Şimdi oluştur'**
  String get reportCreate;

  /// No description provided for @reportsEmpty.
  ///
  /// In tr, this message translates to:
  /// **'Henüz rapor yok.'**
  String get reportsEmpty;

  /// No description provided for @reportDisclaimer.
  ///
  /// In tr, this message translates to:
  /// **'Bu bir gözlem raporudur, tıbbi değerlendirme değildir. Endişeniz varsa doktorunuza danışın.'**
  String get reportDisclaimer;

  /// No description provided for @reportEvening.
  ///
  /// In tr, this message translates to:
  /// **'Akşam raporu'**
  String get reportEvening;

  /// No description provided for @reportWeekly.
  ///
  /// In tr, this message translates to:
  /// **'Doktor için gözlem özeti'**
  String get reportWeekly;

  /// No description provided for @reportAlerts.
  ///
  /// In tr, this message translates to:
  /// **'Uyarılar'**
  String get reportAlerts;

  /// No description provided for @reportAlertCount.
  ///
  /// In tr, this message translates to:
  /// **'× {adet}'**
  String reportAlertCount(int adet);

  /// No description provided for @reportSuggestions.
  ///
  /// In tr, this message translates to:
  /// **'Öneriler'**
  String get reportSuggestions;

  /// No description provided for @demoDone.
  ///
  /// In tr, this message translates to:
  /// **'Tamam'**
  String get demoDone;

  /// No description provided for @demoClock.
  ///
  /// In tr, this message translates to:
  /// **'Simüle saat: {zaman}'**
  String demoClock(String zaman);

  /// No description provided for @demoOffset.
  ///
  /// In tr, this message translates to:
  /// **'Gerçek saatten {dk} dk ileri'**
  String demoOffset(int dk);

  /// No description provided for @demoLocation.
  ///
  /// In tr, this message translates to:
  /// **'Konumu taşı'**
  String get demoLocation;

  /// No description provided for @demoHome.
  ///
  /// In tr, this message translates to:
  /// **'Ev'**
  String get demoHome;

  /// No description provided for @demoMarket.
  ///
  /// In tr, this message translates to:
  /// **'Çarşı'**
  String get demoMarket;

  /// No description provided for @demoNear.
  ///
  /// In tr, this message translates to:
  /// **'Bölge dışı (yakın)'**
  String get demoNear;

  /// No description provided for @demoFar.
  ///
  /// In tr, this message translates to:
  /// **'Uzak'**
  String get demoFar;

  /// No description provided for @demoTime.
  ///
  /// In tr, this message translates to:
  /// **'Saati ileri al'**
  String get demoTime;

  /// No description provided for @demoForward.
  ///
  /// In tr, this message translates to:
  /// **'+{dk} dk'**
  String demoForward(int dk);

  /// No description provided for @demoScenarios.
  ///
  /// In tr, this message translates to:
  /// **'Senaryolar'**
  String get demoScenarios;

  /// No description provided for @demoScMed.
  ///
  /// In tr, this message translates to:
  /// **'İlaç saati geldi'**
  String get demoScMed;

  /// No description provided for @demoScSilent.
  ///
  /// In tr, this message translates to:
  /// **'Telefon sessiz kaldı'**
  String get demoScSilent;

  /// No description provided for @demoScBattery.
  ///
  /// In tr, this message translates to:
  /// **'Pil düşük'**
  String get demoScBattery;

  /// No description provided for @demoScInvite.
  ///
  /// In tr, this message translates to:
  /// **'Sohbet daveti'**
  String get demoScInvite;

  /// No description provided for @demoScEmergency.
  ///
  /// In tr, this message translates to:
  /// **'Acil zincirini ilerlet'**
  String get demoScEmergency;

  /// No description provided for @demoScReport.
  ///
  /// In tr, this message translates to:
  /// **'Akşam raporu'**
  String get demoScReport;

  /// No description provided for @demoReset.
  ///
  /// In tr, this message translates to:
  /// **'Demoyu sıfırla'**
  String get demoReset;

  /// No description provided for @mapAttribution.
  ///
  /// In tr, this message translates to:
  /// **'Esri, HERE, Garmin, © OpenStreetMap'**
  String get mapAttribution;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['tr'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'tr':
      return AppLocalizationsTr();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
