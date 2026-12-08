#define F_CPU 16000000

#include <stdio.h>
#include <stdbool.h>
#include <stdlib.h>

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <avr/eeprom.h>
#include <avr/sleep.h>

/* number of frames to take for an entire recording */
#define N_FRAMES          60
/* exposure time (in ms) */
#define EXPOSURE_TIME_MS  10
/* flash duration (in ms) */
#define FLASH_DURATION_MS  5
/* number of full frames to engage/disengage film */
#define N_ENGAGE           2

/***************************** CALIBRATION ****************************/

/* - Put a test film in the camera.
 * - Run 'e' to engage the film.
 * - Draw a notch on the film with a marker at the start of the window.
 * - Run '+' to advance the film by one full frame.
 *   Check the position of the notch:
 *   If it moved to the end of the window, set EXTRAPOLATE_FRAME to 1.
 *   If it moved to halfway through the window, set EXTRAPOLATE_FRAME to 0.
 *   If it moved anywhere else... well... TODO.
 */
#define EXTRAPOLATE_FRAME 1

/* - Run 'A' to check the duty cycle of the motion sensor.
 *   You will get a few lines with the amount of times the values of 0
 *   and 1 have been read per motion sensor cycle.
 *    [calibrate] motion sensor
 *     A [ 0] [+ 337] [=  337] [ ] [discarded...]
 *     A [ 1] [+ 412] [=  749] [ ] [0: 2829 1: 1132 total: 3961 D: 28.58%]
 *     A [ 2] [+ 408] [= 1157] [ ] [0: 2823 1: 1096 total: 3919 D: 27.97%]
 *     A [ 3] [+ 403] [= 1560] [ ] [0: 2788 1: 1087 total: 3875 D: 28.05%]
 *   TODO: if it were very close to 50%, it would be possible to step
 *         half frames instead of full frames
 */

/* - Run 'B' to check how long it takes do reliably read the back-emf.
 *   You will get a few lines with the first few ADC values read after
 *   the motor pauses, for different amounts of brake times:
 *     [calibrate] back-emf
 *     setting bwd_time to 0
 *     B [ 0] [+ 468] [=  468] [ ] [0:  922, 1:  595, 2:  594, 3:  609, 4:  639, 5:  640, 6:  669, 7:  641]
 *     B [ 1] [+ 415] [=  883] [ ] [0:  918, 1:  592, 2:  627, 3:  621, 4:  645, 5:  617, 6:  594, 7:  598]
 *     B [ 2] [+ 418] [= 1301] [ ] [0:  940, 1:  649, 2:  628, 3:  620, 4:  614, 5:  633, 6:  647, 7:  643]
 *     B [ 3] [+ 410] [= 1711] [ ] [0:  909, 1:  622, 2:  659, 3:  649, 4:  624, 5:  613, 6:  611, 7:  630]
 *     setting bwd_time to 5
 *     B [ 0] [+ 394] [=  394] [ ] [0: 1023, 1:  978, 2:  495, 3:  468, 4:  472, 5:  488, 6:  498, 7:  492]
 *     B [ 1] [+ 413] [=  807] [ ] [0: 1023, 1: 1023, 2:  537, 3:  506, 4:  484, 5:  467, 6:  459, 7:  455]
 *     B [ 2] [+ 402] [= 1209] [ ] [0: 1023, 1: 1023, 2:  545, 3:  508, 4:  481, 5:  472, 6:  464, 7:  464]
 *     B [ 3] [+ 397] [= 1606] [ ] [0: 1023, 1:  694, 2:  511, 3:  474, 4:  461, 5:  463, 6:  476, 7:  494]
 *     setting bwd_time to 15
 *     B [ 0] [+ 398] [=  398] [ ] [0: 1023, 1:  355, 2:  219, 3:  205, 4:  199, 5:  198, 6:  196, 7:  193]
 *     B [ 1] [+ 417] [=  815] [ ] [0: 1023, 1:  461, 2:  233, 3:  221, 4:  217, 5:  213, 6:  210, 7:  213]
 *     B [ 2] [+ 412] [= 1227] [ ] [0: 1023, 1:  381, 2:  225, 3:  206, 4:  200, 5:  195, 6:  196, 7:  195]
 *     B [ 3] [+ 408] [= 1635] [ ] [0: 1023, 1:  403, 2:  223, 3:  208, 4:  202, 5:  202, 6:  199, 7:  202]
 *   Look for the index where the values kind of stabilize. In this
 *   case, it stabilizes around 4. Add 1 for good measure, and set
 *   N_DISCARD_ADC_FOR_BACKEMF to that value (i.e.: 5).
 * - Rebuild and reflash the firmware.
 */
#define N_DISCARD_ADC_FOR_BACKEMF 6

/* - Run 'C' to find out the rate of braking when the motor is actively
 *   powered backwards.
 *   You will get a few lines with the first ADC value read after the
 *   motor pauses, for different amounts of brake times:
 *     [calibrate] rate of active braking
 *     setting bwd_time to 0
 *     C [ 0] [+ 391] [=  391] [ ] [ 653]
 *     C [ 1] [+ 406] [=  797] [ ] [ 599]
 *     C [ 2] [+ 403] [= 1200] [ ] [ 612]
 *     C [ 3] [+ 399] [= 1599] [ ] [ 606]
 *     ADC avg: 605.67
 *     setting bwd_time to 5
 *     C [ 0] [+ 397] [=  397] [ ] [ 471]
 *     C [ 1] [+ 397] [=  794] [ ] [ 484]
 *     C [ 2] [+ 394] [= 1188] [ ] [ 470]
 *     C [ 3] [+ 393] [= 1581] [ ] [ 470]
 *     C [ 4] [+ 388] [= 1969] [ ] [ 491]
 *     C [ 5] [+ 385] [= 2354] [ ] [ 474]
 *     C [ 6] [+ 375] [= 2729] [ ] [ 513]
 *     C [ 7] [+ 372] [= 3101] [ ] [ 478]
 *     C [ 8] [+ 375] [= 3476] [ ] [ 474]
 *     ADC avg: 481.75
 *     setting bwd_time to 15
 *     C [ 0] [+ 380] [=  380] [ ] [ 211]
 *     C [ 1] [+ 390] [=  770] [ ] [ 211]
 *     C [ 2] [+ 387] [= 1157] [ ] [ 205]
 *     C [ 3] [+ 389] [= 1546] [ ] [ 205]
 *     C [ 4] [+ 385] [= 1931] [ ] [ 192]
 *     C [ 5] [+ 378] [= 2309] [ ] [ 197]
 *     C [ 6] [+ 378] [= 2687] [ ] [ 206]
 *     C [ 7] [+ 373] [= 3060] [ ] [ 205]
 *     C [ 8] [+ 373] [= 3433] [ ] [ 202]
 *     ADC avg: 202.88
 *     active_brake_per_ms: 27.89
 *   Round up the active_brake_per_ms value (i.e.: 28), and set
 *   ACTIVE_BRAKE_PER_MS to that value.
 * - Rebuild and reflash the firmware.
 */
#define ACTIVE_BRAKE_PER_MS 28

/* config */
#define BACKEMF_THRESHOLD                24
#define BRAKE_TIME_INIT                   5
#define BRAKE_PERCENTAGE_PER_ITERATION   60
#define BRAKE_TIME_BWD                   30
#define REWIND_TIMEOUT_MS              5000

#define N_READ_ADC_B 8

#if 0
// Same results with:
//  - 20W USB-C UGREEN power supply
//  - my iniu power bank
//  - my laptop

// Olympus Trip 301
#define ACTIVE_BRAKE_PER_MS   34
#define EXTRAPOLATE_FRAME      1
//  0: 1131 1: 3260 total:  4391
// FULL FRAME = 456.66ms
// HALF FRAME = 228.33ms
// with flash: 4 to 5+ fps

// Canon Prima BF-800
#define ACTIVE_BRAKE_PER_MS   28
#define EXTRAPOLATE_FRAME      1
//  0: 3118 1: 1262 total:  4380
// FULL FRAME = 455.52ms
// HALF FRAME = 227.76ms
// with flash: 4 to 5+ fps
/* focal length: 28mm */
/* effective aperture: (measured) ~3.75mm */
#define APERTURE         7.467

// Canon Prima BF-80
#define ACTIVE_BRAKE_PER_MS   30
#define EXTRAPOLATE_FRAME      0
// 0: 1661 1: 1849 total:   3510
// HALF FRAME = 365.04
// with flash: 3 to 4- fps
// This one is too slow, but the motion sensor is half-frame, so it could
// be used for stop motion or multiple exposure.

#endif

/* hardware pins */
#define SHUTTER1 PD5
#define SHUTTER2 PD4
#define MOTOR1   PD2
#define MOTOR2   PD3
#define FLASH    PC2
#define FILM     PC5
#define ADC_PIN  PC4 /* A0 */

#define BRAKE_FACTOR_PER_MS ((100 * ACTIVE_BRAKE_PER_MS) / BRAKE_PERCENTAGE_PER_ITERATION)

// F = 16000000
// ADC_prescaler = 128
// ADC sample at every 13
// Therefore, ADC frequency is ((16000000 / 128) / 13) = 9615.384615385 Hz
// or, 104 us per ADC sample
static uint16_t ms_to_sample_count(uint16_t ms)
{
  uint32_t us = 1000 * (uint32_t) ms;
  /* fast rounded division by 104 */
  return ((us + 52) * 20165u) >> 21;
}

static uint16_t bwd_time;
#define N_ADC_VALUES 768
static uint16_t adc_values[N_ADC_VALUES];
static uint16_t adc_value_idx;
static uint8_t last_brake_count = 0;
static uint8_t last_brake_time = 0;

#define N_READ_ADC_Z N_ADC_VALUES

/******************************** GPIO ********************************/

#define SHUTTER_MASK ((1 << SHUTTER1) | (1 << SHUTTER2))
#define SHUTTER_ON   ((1 << SHUTTER1) | (0 << SHUTTER2))
#define SHUTTER_OFF  ((0 << SHUTTER1) | (0 << SHUTTER2))
#define MOTOR_MASK   ((1 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_FWD    ((1 << MOTOR1)   | (0 << MOTOR2))
#define MOTOR_BWD    ((0 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_OFF    ((0 << MOTOR1)   | (0 << MOTOR2))
#define FLASH_MASK    (1 << FLASH)
#define FILM_MASK     (1 << FILM)

static uint8_t cur_pd = 0;

static void motor_fwd(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_FWD;
  PORTD = cur_pd;
}

static void motor_bwd(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_BWD;
  PORTD = cur_pd;
}

static void motor_off(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_OFF;
  PORTD = cur_pd;
}

static uint8_t get_motor_direction(void)
{
  return (cur_pd & MOTOR_MASK);
}

static void shutter_on(void)
{
  cur_pd = (cur_pd & ~SHUTTER_MASK) | SHUTTER_ON;
  PORTD = cur_pd;
}

static void shutter_off(void)
{
  cur_pd = (cur_pd & ~SHUTTER_MASK) | SHUTTER_OFF;
  PORTD = cur_pd;
}

static uint8_t get_motion_sensor_state(void)
{
  return PINC & FILM_MASK;
}

static void flash_on(void)
{
  PORTC |= FLASH_MASK;
}

static void flash_off(void)
{
  PORTC &= ~FLASH_MASK;
}

static void gpio_setup(void)
{
  /* Set flash pin as output */
  PORTC &= ~(1 << FLASH);
  DDRC  |=  (1 << FLASH);

  /* Set film sensor as input with internal pull-up */
  DDRC  &= ~(1 << FILM);
  PORTC |=  (1 << FILM);

  /* Set shutter and motor pins as output */
  PORTD &= ~(SHUTTER_MASK | MOTOR_MASK);
  DDRD  |=  (SHUTTER_MASK | MOTOR_MASK);
}

/******************************** ADC *********************************/

static void adc_setup(void)
{
  /* make sure ADC is not shut down */
  PRR    &= ~(1 << PRADC);
  /* ADC pin as input */
  DDRC   &= ~(1 << ADC_PIN);
  /* switch pull-up resistor off on ADC pin */
  PORTC  &= ~(1 << ADC_PIN);
  /* digital input disable on ADC pin */
  DIDR0  |=  (1 << ADC_PIN);
  /* select internal 1.1V voltage reference and mux on ADC pin */
  ADMUX   =  (1 << REFS1) | (1 << REFS0) | ADC_PIN;
  /* ADC enable, prescaler 128, with interrupt */
  ADCSRA  =  (1 << ADEN) | (1 << ADIE) | (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0);
  /* free-running mode */
  ADCSRB  =  0x00;
  /* disable analog comparator */
  ACSR   |=  (1 << ACD);
}

static void adc_start(void)
{
  /* set auto trigger */
  ADCSRA |= (1 << ADATE);
  /* start free-running conversion */
  ADCSRA |= (1 << ADSC);
}

/******************************* MILLIS *******************************/
static volatile uint32_t millis_counter = 0;

static void millis_setup(void)
{
  TCCR0A = (1 << WGM01);
  OCR0A  = 249;
  TIMSK0 = (1 << OCIE0A);
  TCCR0B = (1 << CS01) | (1 << CS00);
}

static uint32_t millis(void)
{
  cli();
  uint32_t ret = millis_counter;
  sei();
  return ret;
}

ISR(TIMER0_COMPA_vect)
{
    millis_counter++;
}

/******************************** ISR *********************************/

/* adc */
static volatile uint16_t adc_value;
static volatile uint16_t adc_tick_count;

/* debouncer */
static uint16_t debouncer_16_last;
static uint16_t debouncer_16_change;

/* motion sensor */
static uint16_t motion_sensor_state_last_change;
static uint16_t motion_sensor_state_count_0;
static uint16_t motion_sensor_state_count_1;
static uint16_t motion_sensor_state_count_0_copy;
static uint16_t motion_sensor_state_count_1_copy;
static int8_t full_frame_counter;

static volatile uint8_t new_frame;
static uint16_t new_frame_adc_tick_count;

#if EXTRAPOLATE_FRAME
/* extrapolation */
static bool do_extrapolate_frame;
static uint16_t extrapolate_initial_extra_ticks;
static uint16_t extrapolate_counter;
#endif

static void init_film_state(void)
{
  /* adc */
  adc_value = 0;
  adc_tick_count = 0;

  /* debouncer */
  debouncer_16_last = get_motion_sensor_state() ? 0xFFFF : 0x0000;
  debouncer_16_change = ~debouncer_16_last;

  /* motion sensor */
  motion_sensor_state_last_change = 0;
  motion_sensor_state_count_0 = 0;
  motion_sensor_state_count_1 = 0;
  full_frame_counter = 0;

  new_frame = 0;
  new_frame_adc_tick_count = 0;

#if EXTRAPOLATE_FRAME
  /* extrapolation */
  extrapolate_counter = 0;
#endif
}

ISR(ADC_vect)
{
  /* adc */
  adc_value = ADCW;
  adc_tick_count++;

#if EXTRAPOLATE_FRAME
  /* check for extrapolated frame */
  if (extrapolate_counter && --extrapolate_counter == 0)
    new_frame = 2; /* EXTRAPOLATED FRAME */
#endif

  /* debounce state change using adc ticks (16 different in a row) */
  uint8_t motion_sensor_state = (get_motion_sensor_state() ? 1 : 0);
  uint16_t debouncer_16_new = (debouncer_16_last << 1) | motion_sensor_state;
  if (debouncer_16_new == debouncer_16_change) {
    debouncer_16_change = ~debouncer_16_change;

    /* update motion sensor state count */
    uint16_t motion_sensor_state_count = adc_tick_count - motion_sensor_state_last_change;
    if (motion_sensor_state)
      motion_sensor_state_count_1 = motion_sensor_state_count;
    else
      motion_sensor_state_count_0 = motion_sensor_state_count;
    motion_sensor_state_last_change = adc_tick_count;

    /* new full frame */
    if (motion_sensor_state) {
      uint8_t dir = get_motor_direction();
      if (dir == MOTOR_FWD)
        full_frame_counter++;
      else if (dir == MOTOR_BWD)
        full_frame_counter--;

#if EXTRAPOLATE_FRAME
      /* extrapolation */
      if (do_extrapolate_frame) {
        extrapolate_counter = (extrapolate_initial_extra_ticks + adc_tick_count - new_frame_adc_tick_count) >> 1;
        extrapolate_initial_extra_ticks = 0;
        /* at least 100ms (100 / 0.104 = 962) */
        if (extrapolate_counter < 962)
          extrapolate_counter = 0;
      }
#endif

      /* set new frame */
      new_frame = 1; /* real frame */
      new_frame_adc_tick_count = adc_tick_count;
    }
  }
  debouncer_16_last = debouncer_16_new;
}

static void adc_isr_delay_n(uint16_t discard_n)
{
  cli();
  uint16_t count_to = adc_tick_count + discard_n;
  sei();
  uint16_t local_adc_tick_count;
  do {
    cli();
    local_adc_tick_count = adc_tick_count;
    sei();
  } while (local_adc_tick_count != count_to);
}

static void adc_isr_delay_ms(uint16_t discard_ms)
{
  uint16_t discard_n = ms_to_sample_count(discard_ms);
  adc_isr_delay_n(discard_n);
}

static uint16_t get_adc_value(void)
{
  uint16_t ret;
  cli();
  ret = adc_value;
  sei();
  return ret;
}

/**********************************************************************/
static void motor_bwd_ms(uint8_t discard_bwd_ms)
{
  /* bwd for discard_bwd_n readings */
  if (discard_bwd_ms > 0) {
    motor_bwd();
    adc_isr_delay_ms(discard_bwd_ms);
  }
  motor_off();
}

static void motor_tick_bwd(uint8_t discard_bwd_ms)
{
  motor_bwd_ms(discard_bwd_ms);
  /* discard N_DISCARD_ADC_FOR_BACKEMF readings, and read 1 value */
  adc_isr_delay_n(N_DISCARD_ADC_FOR_BACKEMF + 1);
}

#if 0
static void motor_tick_off(uint8_t discard_off_ms)
{
  motor_off();
  if (discard_off_ms > 0) {
    adc_isr_delay_ms(discard_off_ms);
  } else {
    /* discard at least N_DISCARD_ADC_FOR_BACKEMF readings, and read 1 value */
    adc_isr_delay_n(N_DISCARD_ADC_FOR_BACKEMF + 1);
  }
}
#endif

static void motor_coast(void)
{
  while (get_adc_value() > BACKEMF_THRESHOLD);
}

static void motor_brake(void)
{
  uint8_t dir = get_motor_direction();
  if (dir == MOTOR_BWD) {
    /* brake for a while, open loop, no worries... */
    motor_fwd();
    adc_isr_delay_ms(BRAKE_TIME_BWD);
    /* turn motor off */
    motor_off();
  } else if (dir == MOTOR_FWD) {
    uint32_t t = millis();
    motor_tick_bwd(BRAKE_TIME_INIT);
#if 0
    uint16_t adc_value;
    while ((adc_value = get_adc_value()) > BACKEMF_THRESHOLD) {
      adc_values[last_brake_count++] = adc_value;
      /* TODO mul + shift instead of div */
      bwd_time = adc_value / BRAKE_FACTOR_PER_MS;
      motor_tick_bwd(bwd_time);
    }
#else
    do {
      uint16_t adc_value = get_adc_value();
      adc_values[last_brake_count++] = adc_value;
      /* TODO mul + shift instead of div */
      bwd_time = adc_value / BRAKE_FACTOR_PER_MS;
      if (bwd_time == 0)
        break;
      motor_tick_bwd(bwd_time);
    } while ( 42 );
    /* coast until sensor threshold */
    motor_coast();
#endif
    last_brake_time = millis() - t;
  }
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  adc_isr_delay_ms(EXPOSURE_TIME_MS);
  shutter_off();
}

/**********************************************************************/
static void flash(void)
{
  flash_on();
  adc_isr_delay_ms(FLASH_DURATION_MS);
  flash_off();
}

/******************************* SERIAL *******************************/

static void serial_setup(void)
{
#define BAUD 115200
#define BAUD_TOL 3
#include <util/setbaud.h>
  UBRR0H = UBRRH_VALUE;
  UBRR0L = UBRRL_VALUE;
#if USE_2X
  UCSR0A |=  (1 << U2X0);
#else
  UCSR0A &= ~(1 << U2X0);
#endif
  UCSR0B = (1 << RXEN0) | (1 << TXEN0);
  UCSR0C = (1 << UCSZ00) | (1 << UCSZ01);
}

static int serial_putchar(char c, FILE *stream)
{
  loop_until_bit_is_set(UCSR0A, UDRE0); /* Wait until data register empty. */
  UDR0 = c;
  return 0;
}

static bool serial_available(void)
{
  return UCSR0A & (1 << RXC0);
}

static uint8_t serial_read(void)
{
  return UDR0;
}

static FILE serial_stdout = FDEV_SETUP_STREAM(serial_putchar, NULL, _FDEV_SETUP_WRITE);

#ifdef __AVR__
#define serial_print(fmt, ...) printf_P(PSTR(fmt), ##__VA_ARGS__)
#else
#define serial_print(fmt, ...) printf(fmt, ##__VA_ARGS__)
#endif

/* max 1024 */
static div_t percent02(float val)
{
  int sign = (val < 0.);
  uint32_t val100 = (sign ? -val : val) * 100. + 0.5;
  uint32_t quot32 = ((int64_t) val100 * 1374389535ULL) >> 37; /* magic */
  uint32_t rem32  = val100 - (quot32 * 100);
  div_t ret;
  ret.quot = sign ? -quot32 : quot32;
  ret.rem  = rem32;
  return ret;
}

/**********************************************************************/
typedef enum {
  DO_CALIBRATE_MOTION_SENSOR = 0,
  DO_CALIBRATE_BACK_EMF,
  DO_CALIBRATE_ACTIVE_BRAKING,
  DO_CALIBRATE_PASSIVE_BRAKING,
  DO_CALIBRATE_Z,
  DO_NOTHING,
  DO_PHOTO,
  DO_FLASH,
  NB_ACTIONS,
} ActionType;

static const char action_c[NB_ACTIONS] = { 'A', 'B', 'C', 'D', 'Z', 'N', 'P', 'F' };
static uint32_t action_start_time;
static uint32_t action_last_time;
static void action_taken(uint8_t which, uint8_t action_idx, bool extrapolated)
{
  const uint32_t t = millis();
  serial_print("%c", action_c[which]);                      /* type of action */
  serial_print(" [%2d]", action_idx);                       /* number of times action taken since start of command */
  serial_print(" [+%4" PRIi32 "]", t - action_last_time);   /* time taken since last action */
  serial_print(" [=%5" PRIi32 "]", t - action_start_time);  /* time taken since start of command */
#if EXTRAPOLATE_FRAME
  serial_print(" [%c]", extrapolated ? 'x' : ' ');
#endif
  switch (which) {
  case DO_CALIBRATE_MOTION_SENSOR:
    if (action_idx == 0) {
      serial_print(" [discarded...]");
    } else {
      uint16_t motion_sensor_state_count_total = motion_sensor_state_count_0_copy
                                               + motion_sensor_state_count_1_copy;
      float D = ((float) motion_sensor_state_count_1_copy) / motion_sensor_state_count_total;
      div_t d = percent02(100. * D);
      serial_print(" [0: %4d 1: %4d total: %4d D: %d.%02d%%]",
                   motion_sensor_state_count_0_copy, motion_sensor_state_count_1_copy,
                   motion_sensor_state_count_0_copy + motion_sensor_state_count_1_copy,
                   d.quot, d.rem);
    }
    break;
  case DO_CALIBRATE_BACK_EMF:
    serial_print(" [");
    for (uint8_t i = 0; i < N_READ_ADC_B; i++) {
      if (i != 0)
        serial_print(", ");
      serial_print("%u: %4u", i, adc_values[i]);
    }
    serial_print("]");
    break;
  case DO_CALIBRATE_Z:
    serial_print(" [");
    for (uint16_t i = 0; i < N_READ_ADC_Z; i++) {
      serial_print("%3u: %4u\n", i, adc_values[i]);
    }
    serial_print("]");
    break;
  case DO_CALIBRATE_ACTIVE_BRAKING:
    serial_print(" [%4u]", adc_values[0]);
    break;
  }
#if 0
  if (last_brake_time != 0) {
#if 0
    serial_print("[b%d %d] ", last_brake_count, last_brake_time);
#else
    serial_print("[%d][b", last_brake_time);
    for (uint8_t i = 0; i < last_brake_count; i++) {
      bwd_time = adc_values[i] / BRAKE_FACTOR_PER_MS;
      serial_print(" %d (%d)", adc_values[i], bwd_time);
    }
    serial_print("] ");
#endif
    last_brake_count = 0;
    last_brake_time = 0;
  }
#endif
  serial_print("\n");
  action_last_time = t;
}

static float calibrate_avg;
static bool action(int8_t signed_n, uint8_t which, uint16_t watchdog_time)
{
  uint8_t calibrate_n;
  uint8_t go_forward = (signed_n > 0);
  uint8_t n = go_forward ? signed_n : -signed_n;
  switch (which) {
  case DO_CALIBRATE_ACTIVE_BRAKING:
    calibrate_avg = 0;
    calibrate_n = 0;
    break;
  }

  /* consume leftover extrapolated frame */
  new_frame = 0;

  action_start_time = millis();
  action_last_time = action_start_time;
  for (uint8_t action_idx = 0; action_idx < n; action_idx++) {
    uint32_t watchdog_start_time = millis();
    if (go_forward) {
      motor_fwd();
    } else {
      motor_bwd();
    }
    while ( 42 ) {
      uint32_t t = millis();

      /* watchdog */
      if ((t - watchdog_start_time) >= watchdog_time) {
        motor_off();
        serial_print("%" PRIi32 " watchdog\n", t - action_start_time);
        return false;
      }

      /* wait for new frame */
      if (!new_frame)
        continue;

      bool extrapolated = (new_frame == 2);

      /* consume frame */
      new_frame = 0;

      /* perform action */
      switch (which) {
      case DO_CALIBRATE_MOTION_SENSOR:
        cli();
        motion_sensor_state_count_0_copy = motion_sensor_state_count_0;
        motion_sensor_state_count_1_copy = motion_sensor_state_count_1;
        motion_sensor_state_count_0 = 0;
        motion_sensor_state_count_1 = 0;
        sei();
        action_taken(which, action_idx, extrapolated);
        break;
      case DO_CALIBRATE_BACK_EMF:
        motor_bwd_ms(bwd_time);
        for (uint8_t i = 0; i < N_READ_ADC_B; i++) {
          adc_isr_delay_n(1);
          adc_values[i] = get_adc_value();
        }
        action_taken(which, action_idx, extrapolated);
        break;
      case DO_CALIBRATE_Z:
        /* bwd for discard_bwd_n readings */
        motor_bwd();
        if (bwd_time > 0) {
          adc_isr_delay_ms(bwd_time);
        }
        for (uint16_t i = 0; i < N_READ_ADC_Z; i++) {
          adc_isr_delay_n(1);
          adc_values[i] = get_adc_value();
        }
        motor_off();
        action_taken(which, action_idx, extrapolated);
        break;
      case DO_CALIBRATE_ACTIVE_BRAKING:
        motor_tick_bwd(bwd_time);
        adc_values[0] = get_adc_value();
        if (action_idx > 0) {
          calibrate_avg += adc_values[0];
          calibrate_n++;
        }
        action_taken(which, action_idx, extrapolated);
        break;
      case DO_CALIBRATE_PASSIVE_BRAKING:
        if (action_idx == (n - 1)) {
          motor_off();
          uint16_t max_count = 10000;
          uint16_t last_adc_value = 0;
          adc_value_idx = 0;
          uint8_t small_count = 0;
          while (max_count--) {
            adc_isr_delay_n(1);
            uint16_t cur_adc_value = get_adc_value();
            adc_values[adc_value_idx] = cur_adc_value;
            adc_value_idx = (adc_value_idx + 1) % N_ADC_VALUES;
            if (cur_adc_value == 0) {
              if (++small_count == 8)
                break;
            } else {
              small_count = 0;
            }
          }
#if 0
        adc_value_idx
          adc_isr_delay_n(N_DISCARD_ADC_FOR_BACKEMF);
          for (uint16_t i = 0; i < N_ADC_VALUES; i++) {
          }
#endif
        }
        action_taken(which, action_idx, extrapolated);
        break;

      case DO_NOTHING:
        action_taken(which, action_idx, extrapolated);
        break;
      case DO_PHOTO:
        motor_brake();
        // TODO open shutter, print, close shutter
        action_taken(which, action_idx, extrapolated);
        photo();
#if EXTRAPOLATE_FRAME
        if (action_idx == 0) {
          extrapolate_initial_extra_ticks = ms_to_sample_count(EXPOSURE_TIME_MS + BRAKE_TIME_BWD);
          do_extrapolate_frame = true;
        }
#endif
        break;
      case DO_FLASH:
        action_taken(which, action_idx, extrapolated);
        flash();
#if EXTRAPOLATE_FRAME
        extrapolate_initial_extra_ticks = 0;
        do_extrapolate_frame = true;
#endif
        break;
      }
      break;
    }
  }
  motor_off();
  if (which == DO_CALIBRATE_ACTIVE_BRAKING) {
    calibrate_avg /= (float) calibrate_n;
    div_t d = percent02(calibrate_avg);
    serial_print("ADC avg: %d.%02d\n", d.quot, d.rem);
  }
  return true;
}

/**********************************************************************/

#define SERIAL_PRINT_VAL(name) serial_print(" %-32s %d\n", #name ":", name)

void loop()
{
  float f[8];
  div_t d;

  while (serial_available() > 0) {
#if EXTRAPOLATE_FRAME
    do_extrapolate_frame = false;
#endif

    uint8_t c = serial_read();
    switch (c) {

    /* info */
    case '?':
      serial_print("Camera config:\n");
      SERIAL_PRINT_VAL(ACTIVE_BRAKE_PER_MS);
      SERIAL_PRINT_VAL(EXTRAPOLATE_FRAME);
      SERIAL_PRINT_VAL(EXPOSURE_TIME_MS);
      SERIAL_PRINT_VAL(FLASH_DURATION_MS);
      SERIAL_PRINT_VAL(N_ENGAGE);
      SERIAL_PRINT_VAL(N_FRAMES);
      SERIAL_PRINT_VAL(N_DISCARD_ADC_FOR_BACKEMF);
      SERIAL_PRINT_VAL(BACKEMF_THRESHOLD);
      SERIAL_PRINT_VAL(BRAKE_TIME_INIT);
      SERIAL_PRINT_VAL(BRAKE_PERCENTAGE_PER_ITERATION);
      SERIAL_PRINT_VAL(BRAKE_TIME_BWD);
      SERIAL_PRINT_VAL(REWIND_TIMEOUT_MS);
      break;

    /* engage */
    case 'e':
      serial_print("engaging\n");
      action(+N_ENGAGE, DO_NOTHING, 2000);
      full_frame_counter = 0;
print_full_frame_counter:
      serial_print("full_frame_counter: %d\n", full_frame_counter);
      break;

    /* disengage */
    case 'd':
      serial_print("disengaging\n");
      action(-N_ENGAGE, DO_NOTHING, 2000);
      goto print_full_frame_counter;

    /* calibrate motion sensor */
    case 'A':
      serial_print("[calibrate] motion sensor\n");
      if (!action(+4, DO_CALIBRATE_MOTION_SENSOR, 1000))
        goto print_full_frame_counter;
      goto rewind;

    /* calibrate back-emf */
    case 'B':
      serial_print("[calibrate] back-emf\n");
      for (uint8_t i = 0; i < 3; i++) {
        static const uint16_t bwd_times[3] = { 0, 5, 15 };
        static const uint8_t n[3] = { +4, +4, +4 };
        bwd_time = bwd_times[i];
        serial_print("setting bwd_time to %d\n", bwd_time);
        if (!action(n[i], DO_CALIBRATE_BACK_EMF, 1000))
          goto print_full_frame_counter;
      }
      goto rewind;

    /* calibrate Z */
    case 'Z':
      serial_print("[calibrate] Z\n");
      for (uint8_t i = 0; i < 3; i++) {
        static const uint16_t bwd_times[3] = { 0, 5, 15 };
        static const uint8_t n[3] = { +4, +4, +4 };
        bwd_time = bwd_times[i];
        serial_print("setting bwd_time to %d\n", bwd_time);
        if (!action(n[i], DO_CALIBRATE_Z, 1000))
          goto print_full_frame_counter;
      }
      goto rewind;

    /* calibrate rate of active braking */
    case 'C':
      serial_print("[calibrate] rate of active braking\n");
      for (uint8_t i = 0; i < 3; i++) {
        static const uint16_t bwd_times[3] = { 0, 5, 15 };
        static const uint8_t n[3] = { +4, +9, +9 };
        bwd_time = bwd_times[i];
        serial_print("setting bwd_time to %d\n", bwd_time);
        if (!action(n[i], DO_CALIBRATE_ACTIVE_BRAKING, 1000))
          goto print_full_frame_counter;
        f[i] = calibrate_avg;
      }
      d = percent02((f[1] - f[2]) / 10.);
      serial_print("active_brake_per_ms: %d.%02d\n", d.quot, d.rem);
      goto rewind;

    case 'D':
      serial_print("[calibrate] rate of passive braking\n");
      if (!action(+4, DO_CALIBRATE_PASSIVE_BRAKING, 1000))
        goto print_full_frame_counter;
      for (uint16_t i = 0; i < N_ADC_VALUES; i++) {
        uint16_t idx = (adc_value_idx + i) % N_ADC_VALUES;
        serial_print("%u,%u\n", i, adc_values[idx]);
      }
      goto rewind;

    /* take N_FRAMES photos */
    case 'p':
      serial_print("photo\n");
      action(+N_FRAMES, DO_PHOTO, 1000);
      goto print_full_frame_counter;

    /* take N_FRAMES flashes */
    case 'x':
      serial_print("flash\n");
      shutter_on();
      action(+N_FRAMES, DO_FLASH, 1000);
      shutter_off();
      goto print_full_frame_counter;

    /* rewind */
    case 'r':
rewind:
      serial_print("rewinding %d full frames\n", full_frame_counter);
      if (full_frame_counter > 0)
        action(-full_frame_counter, DO_NOTHING, REWIND_TIMEOUT_MS);
      break;

    /* forward 1 */
    case '+':
      serial_print("fwd 1\n");
      action(+1, DO_NOTHING, 1000);
      goto print_full_frame_counter;

    /* rewind 1 */
    case '-':
      serial_print("back 1\n");
      action(-1, DO_NOTHING, 1000);
      goto print_full_frame_counter;

    /* debug */
    case '0':
      shutter_off();
      serial_print("SHUTTER OFF\n");
      break;
    case '1':
      shutter_on();
      serial_print("SHUTTER ON\n");
      break;
    case '2':
      motor_brake();
      serial_print("MOTOR BRAKE\n");
      break;
    case '3':
      motor_fwd();
      serial_print("MOTOR FWD\n");
      break;
    case '4':
      motor_bwd();
      serial_print("MOTOR BWD\n");
      break;
    case '5':
      flash();
      serial_print("FLASH\n");
      break;
    }
  }
}

void setup()
{
  millis_setup();
  gpio_setup();

  adc_setup();
  adc_start();

  init_film_state();

  /* enable interrupts */
  sei();

  serial_setup();
  stdout = &serial_stdout;
  serial_print("** Camera ready\n");
}

void main(void)
{
  setup();
  while ( 42 )
    loop();
}
