#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

using Clock = std::chrono::steady_clock;
constexpr uint64_t increments = 1000000;
constexpr unsigned race_threads = 10;
// Intentional data race for Task 3. Volatile is NOT synchronization.
volatile uint64_t unsafe_counter = 0;
uint64_t safe_counter = 0;
std::mutex counter_lock;

class StartGate {
    std::mutex m;
    std::condition_variable cv;
    bool open = false;
public:
    void wait() { std::unique_lock<std::mutex> lock(m); cv.wait(lock, [&]{return open;}); }
    void release() { { std::lock_guard<std::mutex> lock(m); open = true; } cv.notify_all(); }
};

uint64_t kernel(uint64_t begin, uint64_t end) {
    uint64_t total = 0;
    for (uint64_t i = begin; i < end; ++i) {
        uint64_t x = i + UINT64_C(0x9e3779b97f4a7c15);
        for (int k = 0; k < 32; ++k) {
            x ^= x >> 30; x *= UINT64_C(0xbf58476d1ce4e5b9);
            x ^= x >> 27; x *= UINT64_C(0x94d049bb133111eb);
            x ^= x >> 31;
        }
        total += x; // Unsigned wraparound is defined; checksum is partition independent.
    }
    return total;
}

void scale(unsigned n, uint64_t work) {
    std::vector<uint64_t> sums(n, 0);
    std::vector<std::thread> workers;
    workers.reserve(n);
    StartGate gate;
    auto start = Clock::now();
    for (unsigned t = 0; t < n; ++t) {
        const uint64_t begin = (work / n) * t + std::min<uint64_t>(t, work % n);
        const uint64_t end = (work / n) * (t + 1) + std::min<uint64_t>(t + 1, work % n);
        workers.emplace_back([&, t, begin, end] { gate.wait(); sums[t] = kernel(begin, end); });
    }
    gate.release();
    for (auto &t : workers) t.join();
    uint64_t total = 0;
    for (auto x : sums) total += x;
    double seconds = std::chrono::duration<double>(Clock::now() - start).count();
    std::cout << std::setprecision(12) << seconds << ',' << total << '\n';
}

void race(bool locked) {
    unsafe_counter = 0;
    safe_counter = 0;
    StartGate gate;
    std::vector<std::thread> workers;
    workers.reserve(race_threads);
    auto start = Clock::now();
    for (unsigned t = 0; t < race_threads; ++t) {
        workers.emplace_back([&] {
            gate.wait(); // Only coordinates start; does NOT protect the unsafe counter.
            if (locked) {
                for (uint64_t i = 0; i < increments; ++i) {
                    std::lock_guard<std::mutex> lock(counter_lock);
                    ++safe_counter;
                }
            } else {
                for (uint64_t i = 0; i < increments; ++i) ++unsafe_counter;
            }
        });
    }
    gate.release();
    for (auto &t : workers) t.join();
    const double ms = std::chrono::duration<double, std::milli>(Clock::now() - start).count();
    const uint64_t result = locked ? safe_counter : unsafe_counter;
    std::cout << std::setprecision(12) << ms << ',' << result << '\n';
}

int main(int argc, char **argv) {
    try {
        if (argc == 4 && std::string(argv[1]) == "scale") {
            unsigned n = std::stoul(argv[2]);
            uint64_t work = std::stoull(argv[3]);
            if (n == 0 || n > 256 || work == 0) throw std::runtime_error("Invalid arguments");
            scale(n, work);
        } else if (argc == 3 && std::string(argv[1]) == "race") {
            std::string mode = argv[2];
            if (mode != "locked" && mode != "unlocked") throw std::runtime_error("Invalid mode");
            race(mode == "locked");
        } else {
            std::cerr << "Usage: lab_bench scale THREADS WORK | lab_bench race locked|unlocked\n";
            return 2;
        }
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
